# Vapor98 SE for Omarchy

Vapor98 SE is the blue second edition for Omarchy 4 with Lua Hyprland. **Memphis Beta** brings the marble bust to a tropical beach with rolling waves, palms and a blue figure under the Japanese title **ウィンドウズ・メンフィス**. The widgets, Control Panel and Dell Music browser use silver `#C0C0C0` faces, a `#000080` to `#1084D0` title gradient and raised window buttons. Other applications keep their own window controls.

## Install and switch

Copy **Vapor98SE.run** to the Omarchy Downloads folder. Run this command as your regular user in a working Hyprland session to install SE and keep your current theme selected.

```sh
bash ~/Downloads/Vapor98SE.run
```

If SE is already installed, the same command adds both Memphis Beta wallpapers and updates Display Properties. It backs up changed SE files under `~/.local/state/vapor98se/before-display-*` and preserves local edits. If SE is currently active, use `bash ~/Downloads/Vapor98SE.run memphis-pixel` to update and select the pixel art in one step. Use `memphis` for the smooth version. Reopen any Display Properties window that was open during installation.

To install and switch immediately, append `activate`. The Memphis taskbar always runs along the bottom. The optional `activate --bottom` setting also moves Omarchy's fallback bar to the bottom during SE use. Missing packages may trigger a pacman prompt.

If you have the source archive, extract `vapor98se.tar.gz` in a fresh directory and run `bash vapor98se/install.sh` there. Both installers create a separate theme, user services, launcher, terminal extras and an optional LazyVim plugin. GitS, pink Vapor98, the main Hyprland configuration and the VM login fix stay in place.

Once installed, choose **vapor98se** in Omarchy's theme menu or run one of these commands.

| Action | Command |
| --- | --- |
| Switch to SE | `bash ~/.local/share/vapor98se-kit/install.sh activate` |
| Start the Memphis taskbar on active SE | `bash ~/.local/share/vapor98se-kit/install.sh taskbar` |
| Select Memphis 97 (Sky) on active SE | `bash ~/.local/share/vapor98se-kit/install.sh memphis-97` |
| Select Memphis Beta (Pixel) while using SE | `bash ~/.local/share/vapor98se-kit/install.sh memphis-pixel` |
| Select the smooth Memphis Beta while using SE | `bash ~/.local/share/vapor98se-kit/install.sh memphis` |
| Check theme and services | `bash ~/.local/share/vapor98se-kit/install.sh status` |
| Return to the preceding theme | `bash ~/.local/share/vapor98se-kit/install.sh restore` |
| Restore and retire SE | `bash ~/.local/share/vapor98se-kit/install.sh remove` |

Switching themes stops the departing desktop's widgets and player, interrupting playback. Open a new MS-DOS Prompt to see the SE greeting on solid black. The separate Foot profile retains its 82% opacity. Removal archives the kit, theme and services under `~/.local/state/vapor98se-archive-*` and removes managed extras. It keeps your tasks, music preferences, cache and library index.

## My Computer and Recycle Bin

Open either desktop icon, choose **Start → My Computer** or type `explorer` in **Run**. **Start → Favorites** also includes the Recycle Bin. Each window has its own task button, history and temporary favorites. My Computer lists Home, File System (/), already mounted drives and shares, Control Panel, available Documents and Downloads folders, and the Recycle Bin.

| Control | Action |
| --- | --- |
| Double-click or press Enter | Browse a folder, open a local text document in Notepad or view Properties for other files. |
| Address, Alt+D or Ctrl+L | Enter a Linux path, `~`, a relative path, `file:///`, `My Computer` or `trash:///`. Press Enter to go or Esc to cancel. |
| Address arrow or F4 | Choose a location or a parent folder. |
| Alt+Left / Alt+Right | Go back or forward. The small toolbar arrows list previous or later stops. |
| Backspace or Alt+Up | Go up one level. From / or Recycle Bin this returns to My Computer. |
| View | Choose Large Icons, Small Icons, List or Details. Toggle the web pane, toolbars and status bar. Click a Details heading to sort. |
| Ctrl+H / F5 | Show hidden files or refresh the current folder. |
| Ctrl+C / Ctrl+D | Copy selected paths as text or bookmark the current folder for this window. |

Explorer provides **read-only navigation**. Only Notepad saves edits to opened documents. Items in the Recycle Bin always open in Properties. The Recycle Bin reads the desktop Trash through GIO, with a home Trash fallback on installations without GVFS. Delete, Empty, Restore, Cut, Paste, Rename, New and Undo are inactive in Explorer. Use the standard Omarchy file manager with **Super+Shift+F** for file operations.

Run `python3 -B ~/.local/share/vapor98se-kit/checks/explorer.py` and `python3 -B ~/.local/share/vapor98se-kit/checks/explorer_model.py` to check the frame, menus, navigation and file model.

### My Computer shortcut menu

Right-click **My Computer** on the desktop. **Open** shows the computer overview. **Explore** opens the Linux root directory `/`. **Create Shortcut** adds a link to My Computer on the desktop. **Rename** or **F2** changes only the icon label and leaves the Linux hostname intact.

**Find** searches a local folder by name, text, date, file type or size. Use `*.txt` to match a file extension. The search skips symbolic links and other mounted file systems and stops after 2,000 matches. Double-click a result to visit its folder in Explorer.

**Map Network Drive** accepts `\\server\share` or `smb://server/share`. Enter credentials only when the system prompts you. Linux assigns the mount point through GVfs with SMB support. Explorer needs the GVfs FUSE bridge to browse the share. Memphis does not save passwords or reconnect at login. **Disconnect Network Drive** lists only shares mapped through Memphis in this session. Existing system mounts, including the music library, stay connected.

### System Properties

Choose **My Computer → Properties** from the shortcut menu, select the desktop icon and press **Alt+Enter**, or open **Control Panel → System**. The Run commands `sysdm.cpl` and `control system` open the same window.

| Tab | What you can do |
| --- | --- |
| General | Check the Linux distribution, kernel, computer name, processor and installed memory. |
| Device Manager | Group devices by type or connection. Expand a group and double-click a device to inspect its driver and resources. These details are read-only. |
| Hardware Profiles | Choose an available Linux power profile and press **Apply** or **OK** to activate it. This requires `powerprofilesctl` and a running power profile service. |
| Performance | Check memory and system activity. **File System**, **Graphics** and **Virtual Memory** show storage, display and swap details. |

## Control Panel

Open **Control Panel** from the desktop or My Computer, or type `control` in **Run**. The window shares Explorer's menus, toolbar and address bar. **Large Icons** lays out the 23 classic applets on a continuous 75-pixel grid. Desktop widgets and **Bluetooth Devices** follow immediately and stay at the end even after sorting.

Double-click **Display**, **Keyboard**, **Mouse**, **Network**, **Passwords** or **System** to open its properties. **Desktop Themes** opens Appearance, **Power Management** opens Power Management Properties directly and **Sounds** opens Omarchy's audio controls. **Date/Time** opens the globe when the clock widget is available. The remaining classic icons are placeholders with Open disabled.

Double-click a widget in the last group to hide or restore it. This group shows the widgets available at your screen size, with separate controls for **Calendar** and **Date and Time**. **View → Desktop Widgets** offers **Restore All**, **Minimize All** and **Close All**.

## Notepad

Open **Start → Programs → Accessories → Notepad**, click the Quick Launch pencil or type `notepad` in **Run**. Each document gets a separate window and taskbar button. While SE is active, Omarchy's graphical editor shortcut and plain text files use Notepad. Switching away restores the previous editor unless you selected another one yourself.

Choose **Edit → Word Wrap** or **Edit → Set Font** to change the view. The default is Fixedsys Excelsior at 16 px. **Ctrl+F** opens Find, **F3** repeats the search and **F5** inserts the time and date. A file with `.LOG` alone on the first line gets a new timestamp when opened.

**Ctrl+O** opens a file. The five toolbar buttons go up one level, visit the desktop, create a folder, switch to List and switch to Details. Type a folder name and press Enter to create it, or Esc to cancel. **Ctrl+H** toggles hidden files. **Ctrl+S** saves and **Ctrl+Shift+S** opens Save As. The Text Documents filter adds `.txt` to names without an extension. Select All Files to keep an extensionless name.

New documents use UTF-8 and Linux line endings. Notepad also reads Windows-1252 and byte-order-marked UTF-16 and preserves the document's line ending style. It asks before overwriting external changes.

**Edit → Set Font** previews the installed fonts. Choose Fixedsys, Regular, 9 to restore the native lettering. Script changes the sample alphabet. **File → Page Setup** previews paper size, orientation and margins. Changes apply to this Notepad session. Headers and footers accept `&f` for file name, `&p` for page number, `&d` for date, `&t` for time and `&l`, `&c`, `&r` for alignment. The final Print command uses the system print dialog.

## MS-DOS Prompt

Press **Super+Enter**, open the desktop shortcut, choose **Start → Programs → MS-DOS Prompt** or enter `cmd` in Run. Super+Enter follows the current shell or Files directory. A desktop or Start launch begins in your Linux home. The shell is interactive Bash on a GTK4 VTE terminal. It loads the same SE initialization, `~/.bashrc`, aliases, Starship prompt, Fastfetch information and banner. The installer leaves the installed Foot profile and shell settings alone. Explicit Foot, tmux and Herdr launches still work.

The default **Title Bar (Bold)** uses the same letter shapes as the window caption, spaced evenly for terminal columns. **Auto** uses 8 × 14 cells. Choose **16 × 28** or **24 × 42** for larger letters. The **A** button also offers regular taskbar lettering, Linux Console 8 × 16, Terminal 7 × 12 and JetBrains Mono. Use **Ctrl+plus**, **Ctrl+minus** and **Ctrl+0** to adjust or reset the size in this window.

The prompt keeps the SE color palette and light gray text on an opaque black background. The overlapping windows button opens a new prompt. Use Mark to select text without sending keystrokes to Bash. Press Enter to copy or Esc to cancel. **Ctrl+Shift+C/V** copies and pastes normally. **F11** toggles full screen. Maximize keeps the taskbar visible.

Each console has its own taskbar button. The active one is recessed and checkered with bold text. In the SE layout, restoring a minimized tile remembers its position across up to three tiled windows. Larger stacks follow Hyprland's normal placement.

## Windows Memphis taskbar beta

On an existing active SE installation, run `bash ~/Downloads/Vapor98SE.run taskbar`. The new 28-pixel bar reserves the bottom of the widest display. It hides Omarchy's native bar after the first frame and lets the native dock retract to the screen edge. Stopping the service or switching themes restores the previous visibility settings. The native Omarchy shell still provides system panels and search.

| Control | Action |
| --- | --- |
| Start or Ctrl+Esc | Open the animated menu. Hover over a folder or use arrow keys and Enter. Esc backs out. |
| Windows Update | Open [Memphis Update](#memphis-update) from Start or Control Panel. |
| Update globe | Appears while updates are available. Click the globe or its balloon to review the list. Right-click for **Check Now** or **Show Notification**. |
| Start → Programs | Open the English Windows 98 SE menu with Accessories, Online Services, StartUp and four shortcuts. Grey entries stay disabled. |
| Right-click Start → All Programs | Browse installed Linux apps by name. The list refreshes when the menu opens. |
| Run | Start a program with arguments, open a file or URL, or enter `cmd`, `explorer`, `notepad`, `control` or `desk.cpl`. Input runs without shell expansion. |
| Quick Launch | Browser, mail and text editor. E-mail uses the configured handler or Omarchy's HEY launcher when available. |
| Surface/Restore Desktop | Click the desk lamp to the right of the clock to show the desktop. Click again to return with the existing window positions intact. The button stays available when Quick Launch or the clock is hidden. |
| Multiple Monitors | Click the dual CRT icon to arrange displays. Right-click for Identify Monitors or Display Properties. |
| Task button | Focus a window across numbered workspaces, minimize the active window or restore a minimized one. Right-click for window commands. |
| Network | Double-click the two monitors for connection status. Choose Details for IP and device information. Right-click the icon for Network Settings. |
| Speaker | Click for volume and mute, scroll to adjust, middle-click to mute or right-click for audio settings. |
| Language | Click **En** next to the clock and choose an installed layout. Right-click and select **Properties** to change languages. |
| Clock | Open the calendar, browse months and click Today to return. |
| Right-click an empty area of the bar | Choose **Properties** or toggle **Toolbars → Quick Launch**. Cascade and Tile arrange floating windows on the current workspace. Minimize All uses Show Desktop so the center and side tiles keep their positions. |
| Log Off | Open **Log Off Windows**. Yes ends your graphical session. No, Esc and × return to the desktop. |
| Shut Down | Choose Stand by, Shut down, Restart or Restart in MS-DOS mode. Only OK or Enter on the default button confirms the choice. Esc cancels. |

To use Omarchy's own bar temporarily, run `systemctl --user stop vapor98se-taskbar`. Bring Memphis back with `systemctl --user start vapor98se-taskbar`. The next session or theme activation also starts it. For diagnostics use `journalctl --user -b -u vapor98se-taskbar` and `python3 -B ~/.local/share/vapor98se-kit/checks/taskbar.py`.

### Programs

The menu models an English full setup, including optional tools such as DVD Player. Accessories contains Accessibility, Communications, Entertainment, Games, Internet Tools and System Tools. StartUp starts empty. Personal shortcuts from Taskbar Properties appear below the stock entries.

MS-DOS Prompt, Windows Explorer, Notepad, CD Player, Volume Control and System Information open the corresponding Memphis tools. Internet Explorer and Outlook Express use the local browser and mail handler. Other links depend on installed apps. For example, Paint uses Pinta or another supported drawing program and WordPad can use LibreOffice Writer. Opening Start refreshes availability. Disabled entries ignore both clicks and keyboard shortcuts.

## Welcome to Windows Memphis

The optional login screen uses Omarchy's existing greetd and PAM setup. It appears at boot after disk unlock and again when you log off. Your Linux user name is prefilled. Use **Tab** to switch fields, **Enter** or **OK** to sign in, and **F1** for help. **Cancel**, **×** and **Esc** clear the entry and keep the machine at sign-in.

Run `bash Vapor98SE.run login` in an Omarchy terminal to install it. This **system-wide** option requires sudo. It turns off automatic desktop login, leaves disk encryption alone and does not restart your current desktop. A normal theme update leaves your current boot preference alone.

The installer checks the Omarchy 4.6.3 greeter sources before building the layout. It installs the graphics and view under `/usr/local/share/vapor97-login`, updates the launch line in `/usr/share/omarchy/default/splash/greeter.lua` and uses Omarchy's own configuration generator for `/etc/greetd/config.toml`. VirtualBox gets software rendering and 1× scale. The greeter can fall back to the original view when the system components change. A package update can replace the launcher. Reapply the login option after checking compatibility.

Switching desktop themes leaves the machine-wide sign-in screen in place. Run `bash Vapor98SE.run login-restore` to restore the original greeter and previous automatic login preference before removing the kit. Backups are under `/var/lib/vapor97-login`. From a text console, the same restore operation is available with `sudo /usr/bin/python3 -IB ~/.local/share/vapor98se-kit/config/login_install.py restore`.

## Windows Screen Saver

Open **Control Panel → Display → Screen Saver** or click **Wallpapers** and choose the second tab. **Starfield Simulation** starts after two minutes on a fresh setup with the stock saver enabled. **Settings** controls warp speed (0–10) and density (10–200 stars). **Preview** uses the pending values on all monitors. Move the mouse or press a key to exit. **Apply** saves changes and **Cancel** leaves the last saved choice in place.

**Password protected** asks Omarchy to lock the real session when Starfield starts. **Change** opens the system password tool after confirmation. It changes the Linux login password. **Preview** never requests a password. The system security lock and its screen blanking timer still apply regardless of this checkbox. If the lock timeout is shorter than Wait, the system locks first.

The lower **Settings** button opens Power Management Properties. You can select or save a monitor timeout scheme. The theme leaves disk spindown, standby and hardware controls to Linux. Choose **(None)** to turn off the animation or **Omarchy** to use the original saver and its native schedule. Switching themes releases the Memphis idle service and restores the original saver toggle.

## Passwords and Lock Computer

Open **Control Panel → Passwords** or enter `password.cpl` or `control passwords` in **Run**. **Lock Computer** shows Omarchy's idle timer status and automatic lock delay in minutes and seconds. Choose a delay from one second to 24 hours, then press **Apply** or **OK**. **Lock Now** locks the session immediately.

Changing the delay updates only `idle.lock`. The screen saver wait time, display power settings and Stay Awake setting remain independent. A password-protected screen saver can lock your session sooner.

To change your Linux login password, choose **Change Passwords → Change Password**. The system opens `passwd` in a terminal. Follow the prompts there.

Manual and automatic locks show **Unlock Computer**. A lock requested by password-protected Starfield shows **Windows Screen Saver**. Both accept your Linux password. Press **Enter** or click **OK** to unlock. **Cancel** and **×** clear the entry and return to the locked wallpaper. Move the pointer or press a key to bring the dialog back.

Memphis uses Omarchy's per-user plugin system. On a compatible Omarchy 4.6.3 installation the installer builds `vapor97.lock` from the local system plugin. Only the layout and its graphics are themed. Omarchy still handles password and fingerprint verification. The original files in `/usr/share` stay intact. Switching themes restores the system plugin. If a different lock theme is active, the view is unfamiliar or the desktop is locked, the installer skips activation.

To return to the original layout while keeping the Memphis desktop, run `python3 -B ~/.local/share/vapor98se-kit/widgets/lock_skin.py off` while unlocked. Replace `off` with `on` to reapply. Theme activation and the login hook also recheck the system version and apply the matching view.

## Shut Down Windows

Save your work before shutting down, restarting or leaving Hyprland. **Start → Shut Down** opens the classic confirmation window. **Stand by** suspends the machine. **Shut down** and **Restart** request a normal power-off or reboot through systemd-logind. The dialog respects system inhibitors. Use **Help** or **F1** for the console instructions.

**Restart in MS-DOS mode** switches the active local Omarchy session to an available Linux text console, normally tty3. Once the login prompt is ready, Memphis asks UWSM to end the graphical session. Sign in with your Linux account to reach your usual shell. The command prompt, home directory and startup files remain Linux-native. This option leaves the machine running. If a console cannot be prepared, the desktop stays open.

To return on the standard Omarchy configuration, type `exit` to leave the shell and press **Ctrl+Alt+F1** to reach the graphical sign-in screen. This mode needs a local seat, a free virtual terminal with agetty, and a Hyprland session managed by UWSM.

## Bluetooth Devices

Click the Bluetooth icon beside Network, open **Control Panel → Bluetooth Devices**, press **Super+Ctrl+B** or type `bthprops.cpl` in **Run**. Right-click the icon to go directly to **Add a Device** or **Adapter Settings**. A red X means no adapter is available. Gray means off, a yellow flash indicates a search and a green check indicates a connection.

1. Click **Turn On** if needed, then **Add**. Put the device in pairing mode. **Stop** ends the search early. A search normally lasts 45 seconds.
2. Select the device and click **Pair**. Check its name and address. Compare any codes shown before approving. Trust is optional. The applet can connect immediately and select a matching Bluetooth sound output.
3. Choose **Disconnect** to keep a pairing or **Remove** to forget it. **Properties** shows the address, battery and signal when available, and lets you trust, block or select a connected audio device for sound.

**Hardware** selects an adapter. **Make Discoverable** makes this computer visible for three minutes. **Stop Discovery** hides it sooner. Omarchy's power switch affects all Bluetooth adapters and can disconnect a keyboard or mouse. In VirtualBox, attach a spare USB Bluetooth adapter through **Devices → USB**, then click **Refresh**. Host Bluetooth devices can lose their connection when the guest takes the adapter.

## Network connection

Right-click the tray monitors and choose **Network Settings** or open **Control Panel → Network**. **Configuration** shows the actual adapters and saved profiles. Select a profile to inspect **Properties** or change automatic connection. New wireless joins use temporary profiles. Saved profiles remain available. **Identification** and **Access Control** show Linux host information and permissions.

The two screens light up as the active interface sends and receives data. A red X indicates no usable connection. The speed is the link rate reported by Linux. The byte and packet counts are interface totals. Duration uses the NetworkManager activation time when available and otherwise starts when the applet first sees the link.

**OK** closes the window and leaves the connection running. **Disconnect** asks for confirmation and applies only to that NetworkManager connection. Unmanaged links and **Connect** open the network settings panel.

## Taskbar Properties

Right-click the taskbar and choose **Properties**, or use **Start → Settings → Taskbar & Start Menu**. The Windows Memphis preview responds to each checkbox. **Apply** saves the changes immediately. **OK** saves and closes the dialog. **Cancel** discards unapplied changes.

**Always on top** reserves the bottom 28 pixels. Turn it off to let windows cover the bar. **Auto hide** leaves a two-pixel strip at the bottom. Move the pointer there to reveal the bar, or press **Ctrl+Esc** to open Start. **Show small icons in Start menu** switches to compact rows. **Show clock** controls just the time display. These options and Quick Launch visibility live in `~/.config/vapor98se/taskbar.json` by default.

On **Start Menu Programs**, use **Add** to pin an installed application under Programs. **Remove** unpins a personal shortcut. **Advanced** can rename and reorder shortcuts. These commands take effect immediately and leave the installed applications intact. **Clear** hides previous entries in the Memphis Documents menu and preserves files and other applications' history. Personal shortcuts and the history cutoff live under `~/.local/state/vapor98se/`.

## Keyboard Properties

Open **Control Panel → Keyboard**. On **Language**, choose **Add**, open the language list and type the first few letters to jump to a language. Choose a keyboard layout and press **OK**. To change a variant, double-click an installed language or choose **Properties**. **Set as Default** selects the layout to use at sign-in. **Apply** saves the settings and keeps the window open. **Cancel** discards pending changes.

Choose **Left Alt+Shift**, **Ctrl+Shift** or **None** to control keyboard switching. The tray indicator works with one layout and can be hidden with **Enable indicator on taskbar**. If hidden, use Control Panel to turn it back on. Use **Ctrl+Tab** to switch property pages.

The applet uses the installed XKB catalog. Choose up to four layouts, including at least one Latin layout for Omarchy shortcuts. A non-Latin layout can still be the typing default. Keyboard settings are stored in `~/.config/vapor98se/keyboard.lua` for the SE theme. Applying takes a snapshot of the other keyboard options, including Compose. If you later change XKB options by hand, update that file too. An input method editor is still needed for languages that require text conversion.

On **Speed**, move the sliders and hold a key in the test field to preview character repeat. Blink rate uses the desktop cursor preference where supported and can affect other GTK apps. The applet leaves the Linux login keyboard and shell configuration alone.

## Desktop and window controls

The **Calendar** desktop panel uses the Memphis bitmap font and a Monday-first date grid. Maximize it to view all twelve months. Use the arrows to browse years or **Today** to return to the current year. Click a month to open it in the small panel. **Restore** keeps the selected month in the year you were viewing. The small panel's arrows step one month at a time.

Click **Maximize** on the **Date and Time** desktop panel to open the offline globe. The top line shows the system time zone and current UTC offset. The red pin marks the time zone's representative city. Local and UTC clocks tick every second. Daylight shading updates every five minutes and is approximate. Fixed-offset zones without a city show the corresponding meridian. **Restore** returns to the small clock and uncovers the other desktop panels.

The six desktop shortcuts use original 32 × 32 Windows 98 icons on a 75-pixel grid. Click once to select and double-click to open. Drag on empty wallpaper for a dotted selection rectangle. Ctrl toggles individual icons and Shift adds them. Drag a selected icon to move the group. Ctrl+Z undoes the last move or arrangement. Dropping on an occupied icon or panel leaves the group where it was.

Right-click empty wallpaper to arrange, line up or refresh icons, paste files, create items, customize Active Desktop or open Display Properties. Press Esc to close a menu and F2 to rename a local item. New files use the XDG desktop folder, falling back to `~/Desktop` when the system points it at the entire home folder. Paste copies local files, even from a cut clipboard. Paste Shortcut links to the originals. Briefcase creates a local folder without synchronization.

**Control Panel → Mouse** or **Run → main.cpl** opens Buttons, Pointers and Motion. Try a double-click on the jack-in-the-box. The classic arrow has an 11 × 19 visible shape on a native 32 × 32 canvas. Assign any of 15 bundled shapes to a role, then save the scheme. System Default restores the pre-theme pointer. Speed changes apply to relative input devices. A VirtualBox absolute tablet can follow the host speed. The optional integrated VM pointer helper shows the normal arrow throughout the guest. Wayland limits trails to the Memphis desktop and Mouse Properties.

On the Odyssey G91F, each workspace starts with a **2,880 px center** and **1,120 px on each side** before borders and gaps. The first regular window stays centered. New tiles alternate left and right, stacking vertically on each side. Closing the center promotes a helper. Floating dialogs, Control Panel, Dell Music and full-screen apps are independent of this layout.

For a single supported physical output, the installer selects the fastest advertised 5120 × 1440 mode. In VirtualBox with one Virtual-1 output, it requests 5120 × 1440 at 60 Hz. Other display setups keep their current modes.

- Click **Wallpapers**, type **Memphis** in the list and select **Memphis 97 (Sky)** for the 5120 × 1440 cloud wallpaper. Choose **Fill**, then **OK**. For the beach, choose **Memphis Beta (Pixel)** for fine dithering and green palms or **Memphis Beta** for the smooth blue scene. **Skyline** restores the original blue cloud collage. **Orbit** gives a closer view. Two optional variations marked **Amiga** feature a graphite laptop.
- On a widget, **Minimize** rolls it up to its title, **Maximize** expands it within its side and **Close** hides it. Click the same size button again to restore it.
- Open [Control Panel](#control-panel) to manage individual widgets or the whole desktop. On smaller displays without the shortcut, run `systemctl --user kill --kill-whom=main -s USR1 vapor98se-widgets.service`.
- **Tasks** saves entries locally in `~/.local/state/vapor98se-widgets/todo.json`.

## Display Properties

Right-click the wallpaper and choose **Properties**, or double-click **Wallpapers**, to open the 404 × 448 pixel property sheet. Press **Home** in the list to see the classic teal screen. Use the arrows or type a name to select a picture. **Browse** and drag-and-drop accept local files. For additional permanent choices, put pictures in `~/.config/omarchy/backgrounds/vapor98se/`.

**Memphis Beta (Pixel)** uses one-pixel dithering with **Fill** and no wallpaper filter. Applying it takes a few seconds. FFmpeg renders once at the widest monitor's resolution and then exits. The saved result also works offline. If you change monitor resolution, run `bash ~/.local/share/vapor98se-kit/install.sh memphis-pixel` to render it again. Selecting the raw file in another wallpaper chooser bypasses this step.

The CRT previews your selection. Click the monitor for wallpaper filters. **Fill** uses Omarchy's normal crop and keeps video playback. **Center**, **Tile**, **Stretch** and **Fit** use your widest display's resolution. With **(None)** selected, use **Pattern** or the **Appearance** tab to design a desktop.

**Apply** saves changes and keeps the window open. **OK** saves and closes. **Cancel**, **Esc** and **X** discard changes since the last Apply. The applet uses `omarchy-theme-bg-set` and stores rendered backgrounds in `~/.local/state/vapor98se/display/`. It leaves source images intact.

**Ctrl+Tab** cycles through the pages. **F1** opens help.

- **Screen Saver** opens the animation and power controls.
- **Appearance** previews and saves color and font schemes. Icon labels, menus and selection colors apply to this desktop. Caption colors and fonts apply to Memphis property sheets. Some size and control samples stay in the preview.
- **Effects** sets desktop icon art, size and color, menu animation, smoothing and full icon dragging.
- **Web** places local pictures and images from local HTML on the desktop. Scripts and remote links stay inactive. Folder Options switches between single and double click.
- **Settings** lists advertised modes. On a single output, confirm a new resolution or refresh rate within 15 seconds to keep it. Color depth follows the graphics driver.

## Memphis Update

Choose **Start → Windows Update**, open **Control Panel → Memphis Update**, or enter `wupdmgr.exe` in Run. The Memphis property sheet controls the installed Omarchy updater. Opening it only reads local information.

The Memphis taskbar starts a read-only background check when the last successful check is at least 24 hours old. It catches up when the session starts, rechecks after local package changes and retries failed checks after an hour. The taskbar keeps the last successful list in `~/.local/state/vapor98se/update-check.json`. It runs no installer and requests no administrator password in the background.

The original 16-pixel Windows Update globe appears beside the other tray icons while updates are pending. A pale yellow balloon announces newly available packages or versions. It closes after 15 seconds or when you click its X. The globe stays until a successful check clears the list or the installed package database changes. Repeated checks and restarts with the same pending list do not repeat the balloon. Right-click the globe and choose **Show Notification** to see it again.

* **System Update** shows the version, active channel and restart flag. **Check Now** previews repository updates with `checkupdates` in a temporary database. On Dev it also checks the source checkout. **Update System** runs the interactive `omarchy update` after confirmation. Omarchy may include AUR packages, tools and migrations beyond the preview.
* **Release Channel** offers Stable, RC, Edge and Dev. Selecting a radio button only stages that choice. **Apply** opens a confirmation with **Cancel** selected. Confirming runs `omarchy channel set` for the chosen channel, which changes package sources and starts a full system update. Dev uses a source checkout under `~/omarchy`. Restart when requested so the session picks up any changed paths.
* **Update History** reads up to 150 recent package installations, upgrades and downgrades from the local pacman log. Filter by package group or click **Refresh**.

Save your work before confirming. Omarchy can close programs and request a restart. If sudo requests authentication, its graphical password dialog uses the Unlock Computer layout. The field sends its answer directly to sudo through the askpass pipe. The updater runs as your normal user in a terminal in the applet. Answer any further prompts there. The moving blocks show activity and the terminal gives the actual progress. After the command ends, review the messages and click **Done** to refresh the sheet.

## Multiple Monitors

Click the two screens beside Bluetooth, choose **Display Properties → Settings → Multiple Monitors** or type `monitors.cpl` in Run. Click **Identify** to show each active display's number for a few seconds.

Drag numbered screens to match the desk. Use **Display** to select a screen, including a disabled or mirrored one. The **Screen area** slider chooses its resolution. **Advanced** lists the exact resolutions, refresh rates, scales and orientations. Choose **Duplicate**, **Extend** or **Disconnect** there. At least one independent display must remain on. **Refresh** discards pending edits and reads the connected displays again.

Click **Apply** to test. Choose **Yes** within 15 seconds to keep the layout. **No** or timeout restores the previous settings. The rollback timer runs separately from the window. Confirmed settings are saved under `~/.local/state/vapor98se/omarchy-display-manager/`. The Memphis taskbar checks for a matching saved layout at startup and when displays are reconnected. It checks monitor identities, connectors and available modes before restoring a layout. The applet leaves `~/.config/hypr/monitors.lua` alone.

The installer includes the Omarchy Display Manager helper and the Memphis interface. There is no need to enable the upstream Quickshell bar widget. Using two display managers with automatic restoration at the same time can cause conflicting settings.

## Dell Music

The desktop CD Player shows separate **Artist**, **Album** and **Track** fields. Hover over a clipped name for the full text. **Open Library** and the cover both open My Music.

**My Music** uses Explorer's caption, menus, cloud sidebar, track details and status bar. The desktop, Start menu and CD Player share one music window. Reopening it brings that window to the current workspace and keeps the search. Minimize leaves a task button. If you updated with the old music browser open, close its window once before launching the new version.

Click **My Music**, the album cover or **Open Library**. Use **Ctrl+F** to find a track, artist or album. **Enter** plays the first match. **Ctrl+Space** toggles playback and **F5** rescans. Drag the slider to seek. Closing the browser leaves playback running.

SE reads the existing read-only share at `/mnt/dell-music`. It neither mounts the share nor writes to the server. It refreshes the library every five minutes. The index and artwork stay on this machine under `~/.local/state/vapor98se-music` and `~/.cache/vapor98se-widgets`.

The player tries embedded covers and nearby images first. If both are absent, it uses artist and album tags to look up art through MusicBrainz and the Cover Art Archive. To disable online lookups, set `online_art = false` in `~/.config/vapor98se/music.toml` and run `systemctl --user restart vapor98se-music.service` while SE is active.

## Troubleshooting

If the library is empty, check that `/mnt/dell-music` is accessible and press **F5**. If panels overlap after switching themes, run `systemctl --user restart vapor98se-sync.service`. For startup errors, check `hyprctl configerrors` and `journalctl --user -b -u vapor98se-sync -u vapor98se-widgets -u vapor98se-music`. The installer attempts to restore the preceding theme if activation fails. You can also choose it from Omarchy's theme menu.

See [credits](NOTICE.md) and [artwork prompts](ARTWORK.md).
