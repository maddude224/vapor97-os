#!/usr/bin/env python3
"""Memphis network drives. Map SMB shares with the session's own GVfs daemon."""
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote, unquote, urlsplit

APP_ID = "org.vapor98se.Drives"
TITLES = {"map":"Map Network Drive", "disconnect":"Disconnect Network Drive"}
EXAMPLE = r"Enter \\server\share or smb://server/share."


def share_uri(value):
    """Accept a share root only. Authentication belongs to the native mount prompt."""
    if not value or not value.isprintable():
        raise ValueError(EXAMPLE)
    value = value.strip()
    if value.startswith("\\\\"):
        parts = value[2:].rstrip("\\").split("\\")
        if len(parts) != 2:
            raise ValueError(EXAMPLE)
        host, share = parts
    else:
        uri = urlsplit(value)
        if (uri.scheme != "smb" or not uri.netloc or uri.query or uri.fragment
                or "?" in value or "#" in value or not uri.path.startswith("/")):
            raise ValueError(EXAMPLE)
        host = uri.netloc
        share = unquote(uri.path[1:].rstrip("/"), errors="strict")
    if "@" in host or ":" in host:
        raise ValueError("Enter the server and share only. Sign in when prompted.")
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,252}", host) or ".." in host:
        raise ValueError(EXAMPLE)
    if (not share or len(share) > 255 or share in (".", "..") or not share.isprintable()
            or any(c in share for c in '/\\:*?"<>|')):
        raise ValueError(EXAMPLE)
    return f"smb://{host.lower()}/{quote(share,safe='')}"


def local_path(root, runtime):
    """Explorer accepts local paths. Never launch a URI handler or fall back to a shell."""
    path = root.get_path()
    if not path:
        return None
    path = Path(path)
    if path.parent != Path(runtime)/"gvfs" or path.name in ("", ".", ".."):
        return None
    return str(path)


class Shares:
    """Hold live GMount objects, never reattach to a previously used mount point."""
    def __init__(self, app):
        self.app = app
        self.owned = {}
        self.dialog = None

    def remember(self, uri, mount):
        if uri in self.owned or share_uri(mount.get_root().get_uri()) != uri:
            raise ValueError("This location is not a new Memphis network share.")
        self.owned[uri] = mount
        mount.connect("unmounted", self.forget, uri)
        self.app.hold()

    def forget(self, mount, uri):
        if self.owned.get(uri) is mount:
            del self.owned[uri]
            if self.dialog:
                self.dialog.refresh()
            self.app.release()

    def selected(self, uri):
        mount = self.owned.get(uri)
        if not mount or not mount.can_unmount() or share_uri(mount.get_root().get_uri()) != uri:
            raise ValueError("This connection is no longer available.")
        return mount


class Drives:
    WIDTH = 372
    FIELD = (60,61,209,21)
    ROWS = 6

    def __init__(self, shares, action):
        from gi.repository import Gtk, Gdk
        import notepad_controls as controls
        self.shares, self.action = shares, action
        self.busy = self.pressed = self.selected = None
        self.start, self.open, self.message = 0, True, ""
        self.focus = "path" if action == "map" else "list"
        self.height = 128 if action == "map" else 187
        self.win = Gtk.ApplicationWindow(application=shares.app,title=TITLES[action],
                                        decorated=False,resizable=False,
                                        default_width=self.WIDTH,default_height=self.height)
        self.win.add_css_class("notepad")
        layer = Gtk.Overlay()
        self.win.set_child(layer)
        self.paper = Gtk.DrawingArea(content_width=self.WIDTH, content_height=self.height, focusable=True)
        self.paper.set_draw_func(self.draw)
        layer.set_child(self.paper)
        self.targets = {"ok":(282,32,75,23), "cancel":(282,60,75,23),
                        "help":(333,5,16,14), "close":(351,5,16,14)}
        if action == "map":
            self.field = controls.entry(layer,self.FIELD)
            self.field.set_max_length(520)
            self.field.set_input_hints(Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.NO_EMOJI)
            self.field.connect("notify::has-focus",self.entry_focus)
            self.field.connect("changed",lambda *_: self.refresh())
            self.targets["open"] = (60,89,160,15)
            self.order = ("path","open","ok","cancel")
        else:
            self.targets.update(up=(251,49,16,16),down=(251,131,16,16))
            self.order = ("list","ok","cancel")
        click = Gtk.GestureClick(button=1)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.paper.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed",self.key)
        self.win.add_controller(keys)
        self.win.connect("close-request",self.close)
        self.win.connect("notify::is-active",lambda *_: self.paper.queue_draw())
        self.win.present()
        if action == "map":
            self.field.grab_focus()

    def entry_focus(self,field,*args):
        if field.has_focus():
            self.focus = "path"
            self.paper.queue_draw()

    def refresh(self):
        if self.selected not in self.shares.owned:
            self.selected = None
        self.start = min(self.start, max(0,len(self.shares.owned)-self.ROWS))
        if not self.busy:
            self.message = ""
        self.paper.queue_draw()

    def enabled(self):
        return not self.busy and (bool(self.field.get_text().strip()) if self.action == "map"
                                  else self.selected in self.shares.owned)

    def draw(self, paper, cr, width, height):
        import cairo
        import display_controls as ui
        import display_type as font
        import notepad_controls as controls
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        controls.frame(cr,(0,0,width,height),TITLES[self.action],self.pressed,self.win.is_active())
        for name in ("ok","cancel"):
            ui.button(cr,self.targets[name],"OK" if name=="ok" else "Cancel",
                      down=self.pressed==name,focus=self.focus==name,
                      disabled=name=="ok" and not self.enabled(),
                      default=name==("cancel" if self.focus=="cancel" else "ok"))
        if self.action == "map":
            font.draw(cr,"Drive:",14,38,mnemonic=0)
            controls.combo(cr,(60,33,209,21),"Automatic (GVfs)",disabled=True)
            font.draw(cr,"Path:",14,66,mnemonic=0)
            ui.bevel(cr,self.FIELD,inset=True,fill=ui.WHITE)
            controls.checkbox(cr,60,90,self.open,self.pressed=="open")
            font.draw(cr,"Open in Explorer",78,92,mnemonic=0)
            if self.focus=="open":
                ui.focus_rect(cr,(76,89,88,16))
            status = EXAMPLE
        else:
            font.draw(cr,"Select the drive you want to disconnect:",14,31)
            ui.bevel(cr,(14,47,255,102),inset=True,fill=ui.WHITE)
            names = list(self.shares.owned)
            if not names:
                font.draw(cr,"No drives mapped by Memphis.",23,56,ui.GRAY)
            for i,uri in enumerate(names[self.start:self.start+self.ROWS]):
                y = 50+i*16
                ink = ui.BLACK
                if uri == self.selected:
                    ui.rect(cr,17,y,233,16,ui.NAVY)
                    ink = ui.WHITE
                    if self.focus=="list":
                        ui.focus_rect(cr,(17,y,233,16),0xffff7f)
                font.draw(cr,ui.clipped(unquote(uri),227),20,y+3,ink)
            ui.rect(cr,251,65,16,66,ui.LIGHT)
            ui.arrow(cr,251,49,up=True,disabled=not self.start)
            ui.arrow(cr,251,131,disabled=self.start+self.ROWS>=len(names))
            status = "Only connections made with Map Network Drive are listed."
        font.draw(cr,ui.clipped(self.message or status,width-28),14,height-19)

    def hit(self,x,y):
        from display_controls import contains
        for key,area in self.targets.items():
            if contains(area,x,y):
                return key
        if self.action=="disconnect" and 17<=x<250 and 50<=y<146:
            pos = self.start+int((y-50)//16)
            names = list(self.shares.owned)
            if pos < len(names):
                return names[pos]

    def press(self,gesture,count,x,y):
        self.pressed = self.hit(x,y)
        if not self.pressed and 3<=y<21:
            self.win.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                              gesture.get_current_event_time())
        self.paper.queue_draw()

    def release(self,gesture,count,x,y):
        key,self.pressed = self.pressed,None
        if key and self.hit(x,y)==key:
            self.choose(key)
        self.paper.queue_draw()

    def key(self,controller,keyval,code,state):
        from gi.repository import Gdk
        name = Gdk.keyval_name(keyval)
        if name=="Escape":
            self.win.close()
        elif self.busy:
            return True
        elif name in ("Return","KP_Enter"):
            self.choose("cancel" if self.focus=="cancel" else "ok")
        elif name=="space" and self.focus in ("open","ok","cancel"):
            self.choose(self.focus)
        elif name=="F1":
            self.choose("help")
        elif name in ("Tab","ISO_Left_Tab"):
            step = -1 if state & Gdk.ModifierType.SHIFT_MASK else 1
            self.focus = self.order[(self.order.index(self.focus)+step)%len(self.order)]
            (self.field if self.focus=="path" else self.paper).grab_focus()
        elif self.action=="disconnect" and name in ("Up","Down") and self.shares.owned:
            names = list(self.shares.owned)
            index = names.index(self.selected) if self.selected in names else -1
            index = min(len(names)-1,max(0,index+(1 if name=="Down" else -1)))
            self.selected,self.focus = names[index],"list"
            self.start = max(0,min(index,max(self.start,index-self.ROWS+1)))
        elif self.action=="map" and state & Gdk.ModifierType.ALT_MASK and name in ("p","o"):
            if name=="p":
                self.focus = "path"
                self.field.grab_focus()
            else:
                self.choose("open")
        else:
            return False
        self.paper.queue_draw()
        return True

    def choose(self,key):
        if key in ("cancel","close"):
            self.win.close()
        elif self.busy:
            return
        elif key=="help":
            from notepad_dialogs import Dialog
            import textwrap
            import display_type as font
            import explorer_icons
            text = ("Enter a Windows share path. Linux assigns its mount location. "
                    "Sign in only when the system asks. There is no automatic reconnection."
                    if self.action=="map" else
                    "Choose a Memphis mapping, then click OK to disconnect it. "
                    "Other network and system mounts are left alone.")
            class Help(Dialog):
                def content(self,cr,w,h):
                    explorer_icons.draw(cr,"network",15,40,32)
                    for i,line in enumerate(textwrap.wrap(text,48)):
                        font.draw(cr,line,60,37+i*15)
            Help(self.win,TITLES[self.action],350,142,{"OK":(137,107,75,23)},None).present()
        elif key=="open":
            self.open = not self.open
            self.focus = "open"
            self.paper.grab_focus()
        elif key in self.shares.owned:
            self.selected,self.focus = key,"list"
        elif key in ("up","down"):
            self.start = max(0,min(len(self.shares.owned)-self.ROWS,self.start+(1 if key=="down" else -1)))
        elif key=="ok" and self.enabled():
            self.begin()

    def close(self,*args):
        if self.busy:
            self.busy.cancel()
            self.message = "Canceling..."
            self.paper.queue_draw()
            return True
        self.shares.dialog = None
        return False

    def begin(self):
        from gi.repository import Gio, Gtk
        try:
            if self.action=="map":
                self.uri = share_uri(self.field.get_text())
                if self.uri in self.shares.owned:
                    raise ValueError("This share is already mapped.")
            else:
                self.uri = self.selected
                mount = self.shares.selected(self.uri)
        except ValueError as exc:
            self.message = str(exc)
            return
        self.busy = Gio.Cancellable.new()
        if self.action=="map":
            self.message = "Connecting..."
            self.field.set_sensitive(False)
            self.auth = Gtk.MountOperation.new(self.win)
            # Always ask the native credential helper. No credentials in our text
            # field, stored settings, process arguments or logs.
            self.auth.connect("reply",lambda op,result: op.set_password_save(Gio.PasswordSave.NEVER))
            target = Gio.File.new_for_uri(self.uri)
            target.mount_enclosing_volume(Gio.MountMountFlags.NONE,self.auth,self.busy,self.mapped)
        else:
            self.message = "Disconnecting..."
            # No FORCE flag or force-unmount prompt. Busy shares stay connected.
            mount.unmount_with_operation(Gio.MountUnmountFlags.NONE,None,self.busy,self.disconnected)

    def finish(self,message=""):
        cancelled = self.busy.is_cancelled()
        self.busy,self.auth = None,None
        if cancelled or not message:
            self.win.close()
            return
        self.message = message
        if self.action=="map":
            self.field.set_sensitive(True)
            self.field.grab_focus()
        self.paper.queue_draw()

    def mapped(self,target,result):
        from gi.repository import Gio, GLib
        try:
            target.mount_enclosing_volume_finish(result)
        except GLib.Error as exc:
            if exc.matches(Gio.io_error_quark(),Gio.IOErrorEnum.ALREADY_MOUNTED):
                return self.finish("This share is already connected outside Memphis.")
            return self.finish("Cannot connect. Check the share and sign-in details.")
        # A successful GVfs mount is tracked even if Cancel raced its completion.
        self.auth = None
        target.find_enclosing_mount_async(GLib.PRIORITY_DEFAULT,None,self.found)

    def found(self,target,result):
        from gi.repository import GLib
        import bar_system
        try:
            mount = target.find_enclosing_mount_finish(result)
            self.shares.remember(self.uri,mount)
        except (ValueError,GLib.Error):
            return self.finish("Connected, but Memphis could not identify this mount.")
        if self.open and not self.busy.is_cancelled():
            path = local_path(mount.get_root(), GLib.get_user_runtime_dir())
            if not path:
                return self.finish("Connected. Explorer requires the GVfs FUSE bridge.")
            try:
                bar_system.explorer(path)
            except (ValueError,OSError):
                return self.finish("Connected. Unable to open Explorer.")
        self.finish()

    def disconnected(self,mount,result):
        from gi.repository import GLib
        try:
            mount.unmount_with_operation_finish(result)
        except GLib.Error:
            return self.finish("Cannot disconnect. Close open files and try again.")
        self.shares.forget(mount,self.uri)
        self.finish()


def run(operation):
    if operation not in TITLES:
        return 2
    os.environ.setdefault("GSK_RENDERER","cairo")
    os.environ["GTK_THEME"] = "Adwaita"
    import gi
    gi.require_version("Gtk","4.0")
    gi.require_version("Gdk","4.0")
    from gi.repository import Gtk, Gdk, Gio, GLib
    from notepad import CSS
    import bar_system
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    shares = Shares(app)

    def startup(app):
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),style,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER)

    def activate(app,command):
        args = command.get_arguments()[1:]
        if len(args)!=1 or args[0] not in TITLES:
            return 2
        dialog = shares.dialog
        if dialog and dialog.action!=args[0] and not dialog.busy:
            dialog.win.close()
        if shares.dialog:
            shares.dialog.win.present()
            GLib.idle_add(bar_system.recall_applet,APP_ID)
        else:
            shares.dialog = Drives(shares,args[0])
        return 0

    app.connect("startup",startup)
    app.connect("command-line",activate)
    return app.run([sys.argv[0],operation])


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1]) if len(sys.argv)==2 else 2)
