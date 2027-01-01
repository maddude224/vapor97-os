#!/usr/bin/env python3
"""A Windows Memphis taskbar layer for the Vapor98 SE desktop."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
import signal
import subprocess
import sys


# Load layer-shell before GTK first loads libwayland-client.
LIB = "/usr/lib/libgtk4-layer-shell.so"
if LIB not in os.environ.get("LD_PRELOAD","") and os.path.exists(LIB):
    os.environ["LD_PRELOAD"] = (LIB + " " + os.environ.get("LD_PRELOAD","")).strip()
    os.execv(sys.executable, [sys.executable, "-B", *sys.argv])
os.environ["GTK_THEME"] = "Adwaita"
os.environ.setdefault("GSK_RENDERER","cairo")

import cairo
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
gi.require_version("Gtk4LayerShell","1.0")
from gi.repository import Gtk, Gdk, Gio, GLib, GLibUnix, Gtk4LayerShell as LS
os.environ.pop("LD_PRELOAD",None)

import bar_face as face
import bar_arrange
import bar_language
import bar_network
import bar_updates
import bluetooth_model
import bluetooth_status
import monitor_service
import bar_options
import bar_power
import bar_programs
import program_catalog
import bar_properties_face as properties
import bar_system as system
import bar_popups as popup
import start_face as menu
import shutdown_face
import logoff_face
from display_controls import contains


SESSION_DIALOGS = {"power": shutdown_face, "logout": logoff_face}


def application_list(height):
    items = sorted(((i.get_display_name(), i.get_id()) for i in Gio.AppInfo.get_all()
                    if i.should_show() and i.get_id() and not i.get_id().startswith("-")
                    and i.get_id() not in system.OLD_MUSIC_ENTRIES),
                   key=lambda item: item[0].casefold())
    rows = [(face.app_icon(name), name, "app:"+key) for name,key in items if name]
    capacity = max(8, min(25,(height-50)//20))
    if len(rows) <= capacity:
        return rows
    groups = []
    while rows:
        cut = min(capacity,len(rows))
        if cut < len(rows):
            # Keep all entries starting with the same letter together if possible.
            while cut > 0 and rows[cut][1][0].upper() == rows[cut-1][1][0].upper():
                cut -= 1
        cut = cut or capacity
        group,rows = rows[:cut], rows[cut:]
        a,b = group[0][1][0].upper(),group[-1][1][0].upper()
        label = f"{a} - {b}" if a != b else group[0][1][:10]+" ... "+group[-1][1][:10]
        groups.append(("folder",label,group))
    return groups


class Menu:
    def __init__(self, items, x, y, main=False, language_width=None, small=False, classic=False):
        self.items, self.x, self.y, self.main = items, x, y, main
        self.small, self.classic = small, classic
        if classic:
            self.w, self.h, self.rows = properties.geometry(items)
        elif language_width is None:
            self.w, self.h, self.rows = menu.geometry(items, main, small)
        else:
            self.w, self.h, self.rows = popup.language_geometry(items, language_width)
        self.selected = -1

    def hit(self, x, y):
        for i, bounds in enumerate(self.rows):
            if self.items[i] and contains(bounds, x-self.x, y-self.y):
                return i
        return -1

    def move(self, step):
        for _ in self.items:
            if self.selected < 0 and step < 0:
                self.selected = 0
            self.selected = (self.selected+step) % len(self.items)
            if self.items[self.selected] and self.items[self.selected][2] is not None:
                return
        self.selected = -1


class Taskbar:
    def __init__(self, loop):
        self.loop = loop
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="memphis")
        self.monitors = Gdk.Display.get_default().get_monitors()
        self.monitor = max(self.monitors, key=lambda m: m.get_geometry().width)
        screen = self.monitor.get_geometry()
        self.width, self.height = screen.width, screen.height
        self.tasks, self.active, self.workspace = [], None, 0
        self.desktop = self.pressed = None
        self.popup = None
        self.power = self.held_key = None
        self.menus = []
        self.drag = self.queued = self.waiting = self.audio_pending = False
        self.pending_volume = self.last_hover = None
        self.volume, self.muted = None, False
        self.language = bar_language.Status()
        self.link = bar_network.Monitor()
        self.network = bar_network.State()
        self.network_pending = False
        self.radio = bluetooth_model.Client(self.bluetooth_changed)
        self.monitor_watch = monitor_service.Watch()
        self.bt_state, self.bt_tip = "absent", "Bluetooth Devices"
        self.language_pending, self.language_queued = False, None
        self.now = datetime.now()
        self.slide = 0
        self.reflow = False
        self.started = False
        self.tick = None
        self.running = True
        self.stamp = bar_options.stamp()
        self.options = bar_options.load()
        self.inside = self.hidden = False
        self.hide_timer = None
        self.updates = bar_updates.TrayUpdates(self)
        self.win, self.strip = self.layer(False)
        self.cover, self.canvas = self.layer(True)
        self.strip.set_draw_func(self.draw)
        self.canvas.set_draw_func(self.paint_popup)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.keyboard)
        keys.connect("key-released", self.key_release)
        self.cover.add_controller(keys)
        self.strip.set_has_tooltip(True)
        self.strip.connect("query-tooltip", self.tooltip)
        self.position_bar()
        self.win.present()
        self.schedule_hide()
        GLib.timeout_add(250, self.sync_options)
        system.watch(lambda: GLib.idle_add(self.refresh),
                     lambda reload: GLib.idle_add(self.request_language, reload))
        GLib.timeout_add_seconds(1, self.clock_tick)
        self.request_network()
        self.request_audio()
        self.request_language()
        self.radio.start()
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.hotkey)

    def bluetooth_changed(self):
        state,tip = bluetooth_status.tray(self.radio)
        if state != self.bt_state:
            self.bt_state = state
            self.strip.queue_draw()
        self.bt_tip = tip

    def layer(self, overlay):
        win = Gtk.Window(decorated=False)
        win.set_default_size(self.width,self.height if overlay else face.HEIGHT)
        win.add_css_class("memphis")
        LS.init_for_window(win)
        LS.set_monitor(win, self.monitor)
        LS.set_layer(win,LS.Layer.OVERLAY if overlay else LS.Layer.TOP)
        LS.set_namespace(win,"memphis-menu" if overlay else "memphis-taskbar")
        for edge in (LS.Edge.BOTTOM,LS.Edge.LEFT,LS.Edge.RIGHT):
            LS.set_anchor(win,edge,True)
        if overlay:
            LS.set_anchor(win,LS.Edge.TOP,True)
        LS.set_keyboard_mode(win,LS.KeyboardMode.EXCLUSIVE if overlay else LS.KeyboardMode.NONE)
        LS.set_exclusive_zone(win,-1 if overlay else face.HEIGHT)
        area = Gtk.DrawingArea()
        if overlay:
            self.frame = Gtk.Fixed()
            self.frame.set_size_request(self.width,self.height)
            self.shade = Gtk.DrawingArea(content_width=self.width,content_height=self.height)
            self.shade.set_can_target(False)
            self.shade.set_draw_func(shutdown_face.backdrop)
            self.shade.set_visible(False)
            self.frame.put(self.shade,0,0)
            self.frame.put(area,0,0)
            win.set_child(self.frame)
            target = self.frame
        else:
            area.set_content_width(self.width)
            area.set_content_height(face.HEIGHT)
            target = area
            win.set_child(area)
        click = Gtk.GestureClick(button=0)
        click.connect("pressed", self.press, overlay)
        click.connect("released", self.release, overlay)
        target.add_controller(click)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                              Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll", self.scroll, overlay)
        target.add_controller(scroll)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.motion, overlay)
        if not overlay:
            motion.connect("enter", self.enter)
            motion.connect("leave", self.leave)
        target.add_controller(motion)
        return win, area

    def sync_options(self):
        stamp = bar_options.stamp()
        if self.stamp != stamp:
            self.stamp = stamp
            self.options = bar_options.load()
            if self.popup and not self.power:
                self.dismiss()
            self.hidden = False
            self.position_bar()
            self.schedule_hide()
        return True

    def position_bar(self):
        # Keep a reachable two-pixel edge, even when an application fills the work area.
        above = self.options.on_top or self.options.auto_hide or self.popup
        reserve = self.options.on_top and not self.options.auto_hide
        LS.set_layer(self.win, LS.Layer.TOP if above else LS.Layer.BOTTOM)
        LS.set_exclusive_zone(self.win, face.HEIGHT if reserve else 0)
        LS.set_margin(self.win, LS.Edge.BOTTOM, 2-face.HEIGHT if self.hidden else 0)
        self.strip.queue_draw()

    def reveal(self):
        if self.hide_timer is not None:
            GLib.source_remove(self.hide_timer)
            self.hide_timer = None
        if self.hidden:
            self.hidden = False
            self.position_bar()

    def enter(self,controller,x,y):
        self.inside = True
        self.reveal()

    def leave(self,controller):
        self.inside = False
        self.schedule_hide()

    def schedule_hide(self):
        if self.options.auto_hide and self.hide_timer is None and not self.popup:
            self.hide_timer = GLib.timeout_add(450,self.conceal)

    def conceal(self):
        self.hide_timer = None
        if self.options.auto_hide and not self.popup and not self.inside and not self.pressed and not self.updates.window:
            self.hidden = True
            self.position_bar()
        return False

    def submit(self, fn, *args, done=None):
        def finished(job):
            if not self.running:
                return
            try:
                result = job.result()
            except Exception as exc:
                print(f"Memphis {fn.__name__}: {exc}", file=sys.stderr, flush=True)
                result = None
            if done:
                done(result)
        self.pool.submit(fn,*args).add_done_callback(lambda job: GLib.idle_add(finished,job))

    def clock_tick(self):
        if not system.enabled():
            self.loop.quit()
            return False
        if self.monitors.get_n_items():
            self.monitor_watch.tick(self.monitors,self.submit)
            m = max(self.monitors,key=lambda item: item.get_geometry().width)
            rect = m.get_geometry()
            if m != self.monitor or (rect.width,rect.height) != (self.width,self.height):
                self.reflow = True
                self.loop.quit()
                return False
        now = datetime.now()
        if now.minute != self.now.minute:
            self.strip.queue_draw()
        self.now = now
        self.request_network()
        if self.popup == "clock":
            self.canvas.queue_draw()
        if self.popup == "sound" or now.second % 3 == 0:
            self.request_audio()
        if not self.language_pending:
            self.request_language()
        if now.second % 20 == 0:
            self.refresh()
        return True

    def refresh(self):
        if not self.running:
            return
        if self.waiting:
            self.queued = True
        else:
            self.waiting = True
            GLib.timeout_add(55, self.fetch)

    def fetch(self):
        self.queued = False
        self.submit(system.snapshot,done=self.windows)

    def windows(self, result):
        self.waiting = False
        if result:
            windows, active, workspace = result
            # Hyprland orders the window list by focus. Keep task positions stable.
            order = {w["address"]:i for i,w in enumerate(self.tasks)}
            windows.sort(key=lambda w: order.get(w["address"],len(order)))
            if self.desktop and workspace != self.desktop[1]:
                self.desktop = None
            self.tasks,self.active,self.workspace = windows,active,workspace
            self.strip.queue_draw()
        if self.queued:
            self.refresh()

    def request_network(self):
        if self.network_pending:
            return
        self.network_pending = True
        def changed(state):
            self.network_pending = False
            if state is not None:
                if face.network_icon(self.network) != face.network_icon(state):
                    self.strip.queue_draw()
                self.network = state
        self.submit(self.link.sample, done=changed)

    def request_audio(self):
        if self.audio_pending or self.drag:
            return
        def changed(status):
            self.audio_pending = False
            if status and not self.drag and (self.volume,self.muted) != status:
                self.volume,self.muted = status
                self.strip.queue_draw()
                self.canvas.queue_draw()
        self.audio_pending = True
        self.submit(system.volume,done=changed)

    def request_language(self, reload=False, target=None):
        # Serialize polling, Hyprland notifications and clicks. A stale read
        # must never replace a newer choice, even with two taskbar workers.
        if self.language_pending:
            force, choice = self.language_queued or (False, None)
            self.language_queued = (reload or force, target or choice)
            return

        def changed(status):
            self.language_pending = False
            if status and status != self.language:
                old, self.language = self.language, status
                self.strip.queue_draw()
                if self.popup == "language":
                    if status.items != old.items:
                        self.dismiss()
                    else:
                        self.canvas.queue_draw()
            if self.language_queued:
                args, self.language_queued = self.language_queued, None
                self.request_language(*args)

        self.language_pending = True
        self.submit(bar_language.read, self.language, reload, target, done=changed)

    def adjust(self, value):
        if self.volume is None:
            return
        if value == "mute":
            self.muted = not self.muted
            self.submit(system.set_volume, "mute")
        else:
            self.volume = max(0,min(100,value))
            if self.pending_volume is None:
                GLib.timeout_add(45,self.send_audio)
            self.pending_volume = self.volume
        self.strip.queue_draw()
        self.canvas.queue_draw()

    def send_audio(self):
        value, self.pending_volume = self.pending_volume, None
        self.submit(system.set_volume,value)

    def draw(self, area, cr, width, height):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        face.draw(cr,width,self.tasks,self.active,self.pressed,
                  self.now.strftime("%I:%M %p").lstrip("0"),self.muted,self.volume,bool(self.desktop),
                  self.language.badge,self.options.show_clock,self.options.quick_launch,
                  face.network_icon(self.network),self.bt_state,updates=bool(self.updates.count))
        if not self.started and width >= self.width:
            self.started = True
            # Giving up the stock bar before this layer is usable can strand a user.
            GLib.timeout_add(170, self.take_over)

    def take_over(self):
        if self.win.get_mapped() and self.running:
            self.submit(system.take_over)

    def buttons(self):
        return face.layout(self.width,len(self.tasks),self.language.badge,
                           self.options.show_clock,self.options.quick_launch,updates=bool(self.updates.count))

    def key_at(self,x,y):
        for key, bounds in self.buttons().items():
            if contains(bounds,x,y):
                return key
        return None

    def tooltip(self,area,x,y,keyboard,tip):
        key = self.key_at(x,y)
        if not key or self.popup or self.hidden:
            return False
        strings = {"web":"Launch Web Browser", "show":"Surface/Restore Desktop",
                   "notes":"Notepad", "mail":"E-mail",
                   "network":("Connected to "+self.network.name if self.network.connected else "Not connected"),
                   "bluetooth":self.bt_tip,
                   "monitors":"Multiple Monitors",
                   "updates":self.updates.tooltip,
                   "language":self.language.tooltip,
                   "sound":"Volume: "+("unavailable" if self.volume is None else
                     ("Muted" if self.muted else str(self.volume)+"%")),
                   "clock":self.now.strftime("%A, %B %d, %Y"), "start":"Click here to begin."}
        if key.startswith("task:"):
            w = self.tasks[int(key[5:])]
            title = w["title"] or w["class"]
            where = "Minimized" if w["workspace"]["name"]=="special:minimized" else "Desktop "+w["workspace"]["name"]
            strings[key] = f"{title} ({where})"
        tip.set_text(strings.get(key,key))
        return True

    def dismiss(self):
        self.shade.set_visible(False)
        self.power = None
        if self.tick is not None:
            self.canvas.remove_tick_callback(self.tick)
            self.tick = None
        self.menus = []
        self.popup = self.pressed = self.last_hover = None
        self.drag = False
        self.slide = 0
        GLib.idle_add(self.hide_if_idle)
        self.strip.queue_draw()

    def hide_if_idle(self):
        if not self.popup:
            self.cover.set_visible(False)
            self.position_bar()
            self.schedule_hide()

    def hotkey(self):
        if self.power and self.power.busy:
            return True
        if self.popup:
            self.dismiss()
        else:
            self.start()
        return True

    def place(self, x, y, w, h):
        self.origin = x,y
        self.canvas.set_content_width(w)
        self.canvas.set_content_height(h)
        self.frame.move(self.canvas,x,y)
        self.canvas.queue_draw()

    def fit_menus(self):
        # Keep the animation and redraw surface as small as the menu stack.
        left = min(m.x for m in self.menus)
        top = min(m.y for m in self.menus)
        right = max(m.x+m.w for m in self.menus)
        bottom = max(m.y+m.h for m in self.menus)
        self.place(left,top,right-left,bottom-top)

    def open(self, kind):
        self.updates.hide()
        self.popup = kind
        self.reveal()
        self.position_bar()
        self.pressed = kind
        self.strip.queue_draw()
        if self.menus:
            self.fit_menus()
        elif kind in SESSION_DIALOGS:
            sheet = SESSION_DIALOGS[kind]
            self.power = sheet.Dialog()
            self.shade.set_visible(True)
            w,h = sheet.SIZE
            self.place((self.width-w)//2,(self.height-h)//2,w,h)
        else:
            w,h = getattr(popup,kind.upper())
            x = 9 if kind=="run" else self.width-w-4
            if kind=="sound":
                x = self.buttons()["sound"][0]+9-w//2
            self.place(max(0,min(x,self.width-w)),max(0,self.height-face.HEIGHT-h-1),w,h)
        if not self.cover.get_visible():
            self.cover.present()

    def start(self):
        items = menu.main_menu(program_catalog.resolve())
        capacity = max(10,(self.height-face.HEIGHT-16)//20)
        for index,rows in ((4,bar_programs.menu_items()),(6,bar_programs.recent_items())):
            if not rows:
                continue
            section = items[index][2]
            section.append(None)
            while len(section)+len(rows)>capacity:
                cut = max(0,capacity-len(section)-1)
                section.extend(rows[:cut])
                rows = rows[cut:]
                more = []
                section.append(("folder","More",more))
                section = more
            section.extend(rows)
        root = Menu(items,2,0,True,small=self.options.small)
        root.y = max(0,self.height-24-root.h)
        self.menus = [root]
        self.frame_time = None
        self.slide = root.h
        self.open("start")
        self.tick = self.canvas.add_tick_callback(self.animate)

    def animate(self,widget,clock):
        # The first compositor frame can arrive late on software-rendered VMs.
        now = clock.get_frame_time()
        if self.frame_time is None:
            self.frame_time = now
        elapsed = min(1,max(0,now-self.frame_time)/195000)
        self.slide = round(self.menus[0].h*(1-elapsed)**2)
        widget.queue_draw()
        if not self.slide:
            self.tick = None
            return False
        return True

    def context(self,x,items,classic=False):
        root = Menu(items,0,0,classic=classic)
        root.x = max(0,min(int(x),self.width-root.w))
        root.y = self.height-face.HEIGHT-root.h
        self.menus = [root]
        self.open("context")

    def language_menu(self, button):
        if button == 1:
            items = self.language.items
            self.request_language()
        else:
            items = [("", "Properties...", "keyboard-language")]
        root = Menu(items, 0, 0, language_width=self.width)
        buttons = self.buttons()
        left = min(buttons[k][0] for k in face.TRAY if k in buttons)
        root.x = max(0, left-1-root.w)
        root.y = max(0, self.height-face.HEIGHT+5-root.h)
        self.menus = [root]
        self.open("language")

    def paint_popup(self,area,cr,width,height):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        if self.power:
            self.power.draw(cr)
        elif self.popup == "language":
            popup.draw_language(cr, self.menus[0], self.language.index)
        elif self.popup in ("start","context"):
            cr.translate(-self.origin[0],-self.origin[1])
            for panel in self.menus:
                cr.save()
                cr.rectangle(panel.x,panel.y,panel.w,panel.h)
                cr.clip()
                cr.translate(panel.x,panel.y+(self.slide if panel.main else 0))
                if panel.classic:
                    properties.draw_context(cr,panel)
                else:
                    menu.draw(cr,panel.items,panel.main,panel.selected,panel.small)
                cr.restore()
        elif self.popup=="clock":
            popup.draw_clock(cr,self.year,self.month,self.now)
        elif self.popup=="sound":
            popup.draw_sound(cr,self.volume,self.muted)
        elif self.popup=="run":
            popup.draw_run(cr,self.text,self.error)

    def bar_action(self,key,button,x,clicks=1):
        if key and key.startswith("task:"):
            idx = int(key[5:])
            if idx >= len(self.tasks):
                return
            task = self.tasks[idx]
            self.target = task["address"]
            if button == 3:
                actions = [("app","Restore","win:restore")]
                if task["workspace"]["name"] != "special:minimized":
                    actions.append(("show","Minimize","win:minimize"))
                    if not task.get("fullscreen"):
                        actions.append(("app","Maximize","win:maximize"))
                self.context(x,actions+[None,("shutdown","Close","win:close")])
            elif button == 1:
                self.action("win:minimize" if self.active == self.target else "win:focus")
        elif key == "updates":
            if button == 1 and clicks == 1:
                self.action("update")
            elif button == 3:
                self.context(x, [("default","Open Memphis Update","update"),
                                 ("","Check Now","update-check"), None,
                                 ("","Show Notification","update-balloon")], classic=True)
        elif key == "monitors":
            if button == 1 and clicks == 1:
                self.action("monitors")
            elif button == 3:
                self.context(x, [("default","Multiple Monitors","monitors"),
                                 ("","Identify Monitors","monitors-identify"), None,
                                 ("","Display Properties","display-settings")], classic=True)
        elif key == "bluetooth":
            if button==1 and clicks==1:
                self.action("bluetooth")
            elif button==3:
                self.context(x,bluetooth_status.menu(self.radio),classic=True)
        elif key == "network":
            if button == 1 and clicks == 2:
                self.action("network-status")
            elif button == 3:
                self.context(x, [("default","Status","network-status"), None,
                                 ("","Network Settings...","network")], classic=True)
        elif key == "language" and button in (1, 3):
            self.language_menu(button)
        elif key == "sound" and button == 2:
            self.adjust("mute")
        elif button == 3 and key=="sound":
            self.action("sound")
        elif button == 3:
            floating = bar_arrange.eligible(self.tasks,self.workspace)
            visible = any(w["workspace"].get("id")==self.workspace for w in self.tasks)
            rows = properties.context_items(bool(floating),visible,self.desktop,self.options.quick_launch)
            if key == "start":
                choices = application_list(self.height)
                if choices:
                    rows = [("programs","All Programs",choices), None, *rows]
            self.context(x,rows,classic=True)
        elif button==1:
            if key=="start":
                self.start()
            elif key=="clock":
                self.year,self.month = self.now.year,self.now.month
                self.open("clock")
            elif key=="sound":
                self.request_audio()
                self.open("sound")
            elif key:
                self.action(key)

    def action(self, what):
        self.dismiss()
        if what in ("update", "update-check"):
            self.updates.hide()
            self.updates.acknowledge()
        if what == "update-balloon":
            self.updates.show()
        elif what == "volume-panel":
            self.request_audio()
            self.open("sound")
        elif what.startswith("win:"):
            self.submit(system.window_action,self.target,what[4:],done=lambda _:self.refresh())
        elif what.startswith("arrange:"):
            self.submit(bar_arrange.arrange,what[8:],done=lambda _:self.refresh())
        elif what=="quick-launch":
            try:
                bar_options.update(quick_launch=not self.options.quick_launch)
                self.sync_options()
            except OSError as exc:
                subprocess.Popen(["notify-send","Windows Memphis",str(exc)])
        elif what.startswith("layout:"):
            self.request_language(target=self.language.settings.layouts[int(what[7:])])
        elif what == "show":
            def saved(pair):
                self.desktop = pair
                self.strip.queue_draw()
                self.refresh()
            self.submit(system.show_desktop,self.desktop,done=saved)
        elif what == "run":
            self.text,self.error = "",""
            self.open("run")
        elif what in SESSION_DIALOGS:
            self.open(what)
        else:
            def launch():
                try:
                    system.launch(what)
                except Exception as exc:
                    print("Failed to launch",what,exc,file=sys.stderr)
                    subprocess.Popen(["notify-send","Windows Memphis","Could not start that application."])
            self.submit(launch)

    def power_result(self, choice):
        self.canvas.queue_draw()
        if choice=="cancel":
            self.dismiss()
        elif choice:
            dialog = self.power
            def finished(error):
                if self.power is not dialog:
                    return
                if error=="":
                    self.dismiss()
                else:
                    dialog.busy = False
                    dialog.message = error or "The system could not complete the request."
                    self.canvas.queue_draw()
            self.submit(bar_power.perform,choice,done=finished)

    def menu_hit(self,x,y):
        for depth in reversed(range(len(self.menus))):
            p = self.menus[depth]
            if contains((p.x,p.y,p.w,p.h),x,y):
                return depth,p.hit(x,y)
        return None

    def submenu(self,depth,index,keyboard=False):
        panel = self.menus[depth]
        children = panel.items[index][2]
        self.menus = self.menus[:depth+1]
        if isinstance(children,list):
            child = Menu(children,panel.x+panel.w-5,panel.y+panel.rows[index][1]-3,
                         classic=panel.classic and panel.items[index][0] != "programs")
            child.y = max(0,min(child.y,self.height-face.HEIGHT-child.h))
            if child.x+child.w > self.width:
                child.x = max(0,panel.x-child.w+5)
            if keyboard:
                child.move(1)
            self.menus.append(child)
        self.fit_menus()

    def choose(self,depth,index,keyboard=False):
        if index < 0:
            return
        self.last_hover = None
        panel = self.menus[depth]
        action = panel.items[index][2]
        if action is None:
            return
        panel.selected = index
        if isinstance(action,list):
            self.submenu(depth,index,keyboard)
        else:
            self.action(action)

    def month_shift(self,amount):
        year,month = divmod(self.year*12+self.month-1+amount,12)
        if 1<=year<=9999:
            self.year,self.month = year,month+1
            self.canvas.queue_draw()

    def press(self,gesture,n,x,y,overlay):
        if not overlay:
            self.pressed = self.key_at(x,y)
            self.strip.queue_draw()
            return
        button = gesture.get_current_button()
        if self.power:
            if button==1:
                self.power.press(x-self.origin[0],y-self.origin[1])
                self.canvas.queue_draw()
            return
        match = self.menu_hit(x,y)
        if match:
            depth,index = match
            if index >= 0 and button == 1:
                self.choose(depth,index)
            return
        if y>=self.height-face.HEIGHT:
            key = self.key_at(x,y-self.height+face.HEIGHT)
            previous = self.popup
            if key == previous == "language":
                # A different mouse button swaps the layout and Properties menus.
                if bool(self.menus[0].items[0][0]) != (button == 1):
                    previous = None
            self.dismiss()
            if (key and key != previous) or (button==3 and key!="language"):
                self.bar_action(key,button,x,n)
            return
        x,y = x-self.origin[0],y-self.origin[1]
        if self.popup=="clock" and contains((0,0,*popup.CLOCK),x,y):
            if contains(popup.CLOCK_PREV,x,y):
                self.month_shift(-1)
            if contains(popup.CLOCK_NEXT,x,y):
                self.month_shift(1)
            if contains(popup.CLOCK_TODAY,x,y):
                self.year,self.month = self.now.year,self.now.month
                self.canvas.queue_draw()
        elif self.popup=="sound" and contains((0,0,*popup.SOUND),x,y):
            if contains(popup.SOUND_TRACK,x,y):
                self.drag = True
                self.adjust(popup.slider_value(y))
            elif contains(popup.SOUND_MUTE,x,y):
                self.adjust("mute")
        elif self.popup=="run" and contains((0,0,*popup.RUN),x,y):
            if contains(popup.RUN_OK,x,y):
                self.execute()
            elif contains(popup.RUN_CLOSE,x,y) or contains(popup.RUN_CANCEL,x,y):
                self.dismiss()
        else:
            self.dismiss()

    def release(self,gesture,n,x,y,overlay):
        self.drag = False
        if overlay:
            if self.power and gesture.get_current_button()==1:
                self.power_result(self.power.release(x-self.origin[0],y-self.origin[1]))
            return
        key, self.pressed = self.pressed, None
        self.strip.queue_draw()
        if 0<=x<self.width and 0<=y<face.HEIGHT and self.key_at(x,y)==key:
            self.bar_action(key,gesture.get_current_button(),x,n)
        self.schedule_hide()

    def motion(self,controller,x,y,overlay):
        if not overlay:
            self.pointer = self.key_at(x,y)
        elif self.power and self.power.drag:
            w,h = SESSION_DIALOGS[self.popup].SIZE
            dx,dy = self.power.drag
            self.place(max(0,min(self.width-w,int(x-dx))),max(0,min(self.height-h,int(y-dy))),w,h)
        elif self.popup=="sound" and self.drag:
            self.adjust(popup.slider_value(y-self.origin[1]))
        elif self.menus:
            hit = self.menu_hit(x,y)
            if not hit or hit[1]<0:
                self.last_hover = None
                return
            depth,index = hit
            panel = self.menus[depth]
            if self.last_hover == (panel,index):
                return
            self.last_hover = (panel,index)
            selected = index if panel.items[index][2] is not None else -1
            if panel.selected != selected:
                panel.selected = selected
                self.canvas.queue_draw()
            def reveal():
                if self.last_hover == (panel,index) and panel in self.menus:
                    self.submenu(depth,index)
            GLib.timeout_add(150,reveal)

    def scroll(self,controller,dx,dy,overlay):
        direction = 1 if dy>0 else -1
        if overlay and self.popup=="clock":
            self.month_shift(direction)
        elif (overlay and self.popup=="sound") or (not overlay and getattr(self,"pointer",None)=="sound"):
            if self.volume is not None:
                self.adjust(self.volume-direction*3)
        return True

    def execute(self):
        if not self.text.strip():
            return
        try:
            system.run_line(self.text)
        except (ValueError, OSError, RuntimeError) as err:
            self.error = str(err)
            self.canvas.queue_draw()
        else:
            self.dismiss()

    def key_release(self,controller,keyval,code,mods):
        if self.held_key==code:
            self.held_key = None

    def keyboard(self,controller,keyval,code,mods):
        key = Gdk.keyval_name(keyval) or ""
        # Holding Enter to open a session dialog must never confirm its default.
        if self.power:
            if code!=self.held_key or key in ("Up","Down","Left","Right"):
                self.power_result(self.power.key(key,bool(mods & Gdk.ModifierType.SHIFT_MASK)))
            self.held_key = code
            return True
        self.held_key = code
        if key == "Escape":
            if len(self.menus)>1:
                self.last_hover = None
                self.menus.pop()
                self.fit_menus()
                self.canvas.queue_draw()
            else:
                self.dismiss()
        elif self.popup=="run":
            self.error = ""
            if key in ("Return","KP_Enter"):
                self.execute()
            elif key=="BackSpace":
                self.text = self.text[:-1]
            elif key.lower()=="v" and mods & Gdk.ModifierType.CONTROL_MASK:
                def paste(clip,result):
                    if self.popup=="run":
                        try:
                            text = clip.read_text_finish(result)
                        except GLib.Error:
                            return
                        if text:
                            self.text = (self.text+text.splitlines()[0])[:512]
                            self.canvas.queue_draw()
                self.cover.get_clipboard().read_text_async(None,paste)
            elif key.lower()=="u" and mods & Gdk.ModifierType.CONTROL_MASK:
                self.text = ""
            else:
                char = chr(Gdk.keyval_to_unicode(keyval))
                if char.isprintable() and len(self.text)<512:
                    self.text += char
        elif self.popup=="sound":
            if key.lower()=="m":
                self.adjust("mute")
            elif self.volume is not None and key in ("Up","Down"):
                self.adjust(self.volume+(2 if key=="Up" else -2))
        elif self.popup=="clock" and key in ("Left","Right"):
            self.month_shift(1 if key=="Right" else -1)
        elif self.menus:
            self.last_hover = None
            panel = self.menus[-1]
            if key in ("Up","Down"):
                panel.move(-1 if key=="Up" else 1)
            elif key == "Left" and len(self.menus)>1:
                self.menus.pop()
                self.fit_menus()
            elif key in ("Return","KP_Enter","Right","space") and panel.selected>=0:
                if key!="Right" or isinstance(panel.items[panel.selected][2],list):
                    self.choose(len(self.menus)-1,panel.selected,True)
            elif len(key)==1:
                for i,item in enumerate(panel.items):
                    if not item or item[2] is None:
                        continue
                    m = properties.mnemonic(item) if panel.classic else menu.mnemonic(item) if panel.main else 0
                    if item and m is not None and key.lower()==item[1][m].lower():
                        self.choose(len(self.menus)-1,i,True)
                        break
        self.canvas.queue_draw()
        return True


def main():
    if not system.enabled():
        return
    GLib.set_prgname("org.vapor98se.Taskbar")
    Gtk.init()
    if not LS.is_supported():
        sys.exit("A layer-shell compositor is required.")
    css = Gtk.CssProvider()
    css.load_from_data(b"window.memphis {background: transparent; border: none; box-shadow: none;} "
                       b"tooltip { background:#ffffe1; border:1px solid black; border-radius:0; } "
                       b"tooltip label {color:black; font: 11px Sans;}")
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_USER)
    loop = GLib.MainLoop()
    bar = Taskbar(loop)
    for sig in (signal.SIGINT,signal.SIGTERM):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT,sig,lambda: (loop.quit(),False)[1])
    loop.run()
    bar.running = False
    bar.updates.hide()
    bar.radio.close()
    bar.pool.shutdown(wait=True,cancel_futures=True)
    if bar.reflow:
        os.execv(sys.executable,[sys.executable,"-B",*sys.argv])


if __name__=="__main__":
    main()
