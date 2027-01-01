# Release notes

## v0.2 · Memphis Edition · Concept preview

- Start → Programs brings back the Windows 98 SE folders and shortcuts. Available programs open Memphis or Linux apps. Missing programs have embossed grey labels and ignore clicks and keyboard shortcuts. Right-click Start for All Programs.
- Fresh installs include the Multiple Monitors helper and the Programs artwork.

- Memphis checks for updates daily while the taskbar is running. A tray globe opens the package list and a notification balloon announces new versions.

- Windows Update in Start opens the Memphis Update Control Panel applet for Omarchy updates, release channels and package history. System changes require confirmation. The password dialog uses sudo's askpass interface.

- Multiple Monitors brings Omarchy Display Manager to the Memphis tray with a numbered monitor layout, Identify, display modes, mirroring, profiles and a timed rollback.
- Surface/Restore Desktop now uses the Memphis desk lamp at the far right of the taskbar.
- CD Player uses the desktop bitmap lettering for artist, album, track, times and Open Library. The button sits along the bottom inset.

- MS-DOS Prompt defaults to the title bar lettering in fixed 8 × 14 cells on opaque black. It keeps the SE palette, Bash startup and Fastfetch. The Linux console font remains available from the font menu.

- Bluetooth Devices opens from the tray, Control Panel and Super+Ctrl+B. It supports discovery, pairing, connection, trust, blocking, removal and adapter controls through BlueZ.

- Control Panel uses Explorer's menus, toolbar and address bar, the classic two-line heading and 23 Windows 98 SE applet icons on a 75-pixel grid. Installed controls open from their icons. The remaining icons are placeholders. Widget controls follow the applets, with group commands under View → Desktop Widgets.

- Right-click My Computer to explore the Linux root, find local files, map or disconnect SMB shares, create a shortcut, rename the desktop icon or open System Properties.

- System Properties adds General, Device Manager, Hardware Profiles and Performance. Inspect Linux devices by type or connection, choose a supported power profile and view file system, graphics and swap details.

- Control Panel → Passwords can set the automatic lock delay, lock the session immediately or open the system password tool. Manual and automatic locks show Unlock Computer. The protected screen saver keeps its Windows Screen Saver dialog.

- The desktop adds an animated right-click menu, marquee selection, group dragging and Undo Move. Mouse Properties includes the Memphis97 pointer theme. Display Properties adds editable Appearance, Effects, Web and Settings pages.

- The Network control panel now opens from a classic tray shortcut menu. Display Properties adds Starfield Simulation with a live monitor, fullscreen preview, password protection and monitor power settings.

- Double-click the two monitors in the Memphis tray to see live network status. The original 16 × 16 icons show activity and disconnection.

- Notepad adds classic Page Setup and Set Font windows, original-size Find controls and an Open and Save As toolbar with five Windows 98 SE buttons.

- Notepad becomes the default graphical text editor while Vapor98 SE is active. It includes Fixedsys Excelsior, classic file dialogs, Find, Word Wrap and plain text editing from Explorer.

- The optional Windows Memphis greeter adds a two-field welcome dialog at boot and after Log Off. The login installer saves the original sign-in configuration and turns off automatic desktop login.

- Start → Log Off now asks for confirmation. The Windows Screen Saver dialog uses the existing Omarchy lock service and restores the original layout when switching themes.

- Start → Shut Down opens a classic confirmation dialog. MS-DOS mode checks for a working Linux console before requesting a UWSM logout.

- Calendar uses Memphis bitmap lettering and a Monday-first date grid. The maximized view shows all twelve months, with year navigation, a Today button and clickable months.

- Right-click the Memphis bar to open Taskbar Properties, toggle Quick Launch or arrange floating windows. The new property sheet previews taskbar settings and manages personal Start menu shortcuts and recent documents.

- Keyboard Properties adds Speed and Language tabs to Control Panel. The two-letter language indicator by the clock switches layouts and opens the applet.

- My Music uses Explorer's controls and brings its single window to the active workspace. The Memphis menu omits the two earlier music launchers.
- Maximizing the Date and Time desktop panel shows a shaded globe, a time zone pin, the zone name, UTC offset and two ticking clocks.
- Desktop shortcuts use native 32 × 32 Windows 98 icons and compact labels on the same 75-pixel grid at desktop and ultrawide resolutions.
- Display Properties includes Memphis 97 (Sky), a 5120 × 1440 wallpaper with a compact centered flag and wordmark.
- My Computer and Recycle Bin open a Windows 98 style browser with six menus, an editable Address bar, history, four views, Linux paths, mounted volumes and a read-only Trash.
- MS-DOS Prompt opens Bash with the original SE startup, the Control Panel's blue title gradient and functioning window controls. Super+Enter follows the active folder.
- Task buttons use the measured raised and checked states. Minimized tiles can return to their center, left or right position.

## v0.1 · Memphis Edition · Concept preview

The first public build includes the animated Windows Memphis Start menu, a 28-pixel taskbar, Quick Launch, a volume control and calendar, a classic Display Properties dialog, and the 32:9 centered layout. Both beach wallpapers are included.

### Tested

- Omarchy 4 with Lua Hyprland in VirtualBox at 5120 × 1440.
- Start menu navigation, Run, application launch, minimizing and restoring a window, Show Desktop, volume changes and switching wallpapers.
- Restoring the stock bar and dock, with the original shell configuration restored byte for byte on the test VM.

### Preview limits

- The taskbar uses the widest display. Test multi-monitor setups before daily use.
- The network, search and power controls use Omarchy panels.
- The music browser needs a separately configured read-only library mount.
- The pixel wallpaper uses a 2172 × 724 source. Display Properties renders its dithering at the monitor resolution.
