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
| Select Memphis Beta (Pixel) while using SE | `bash ~/.local/share/vapor98se-kit/install.sh memphis-pixel` |
| Select the smooth Memphis Beta while using SE | `bash ~/.local/share/vapor98se-kit/install.sh memphis` |
| Check theme and services | `bash ~/.local/share/vapor98se-kit/install.sh status` |
| Return to the preceding theme | `bash ~/.local/share/vapor98se-kit/install.sh restore` |
| Restore and retire SE | `bash ~/.local/share/vapor98se-kit/install.sh remove` |

Switching themes stops the departing desktop's widgets and player, interrupting playback. Both existing and new Foot terminals use black at 82% opacity. Open a new terminal to see the SE greeting. Removal archives the kit, theme and services under `~/.local/state/vapor98se-archive-*` and removes managed extras. It keeps your tasks, music preferences, cache and library index.

## Windows Memphis taskbar beta

On an existing active SE installation, run `bash ~/Downloads/Vapor98SE.run taskbar`. The new 28-pixel bar reserves the bottom of the widest display. It hides Omarchy's native bar after the first frame and lets the native dock retract to the screen edge. Stopping the service or switching themes restores the previous visibility settings. The native Omarchy shell still provides system panels and search.

| Control | Action |
| --- | --- |
| Start or Ctrl+Esc | Open the animated menu. Hover over a folder or use arrow keys and Enter. Esc backs out. |
| Programs → All Programs | Browse installed apps by name. The list refreshes when Start opens. |
| Run | Start a program with arguments, open a file or URL, or enter `cmd`, `explorer`, `notepad`, `control` or `desk.cpl`. Input runs without shell expansion. |
| Quick Launch | From left to right, Show Desktop, browser, mail and text editor. E-mail uses the configured handler or Omarchy's HEY launcher when available. |
| Show Desktop | Switch to an empty workspace. Click again to return with the existing window positions intact. |
| Task button | Focus a window across numbered workspaces, minimize the active window or restore a minimized one. Right-click for window commands. |
| Network and speaker | Click Network for Omarchy's panel. Click the speaker for volume and mute, scroll to adjust, middle-click to mute or right-click for audio settings. |
| Clock | Open the calendar, browse months and click Today to return. |
| Log Off or Shut Down | Open Omarchy's system menu to choose and confirm the intended operation. |

To use Omarchy's own bar temporarily, run `systemctl --user stop vapor98se-taskbar`. Bring Memphis back with `systemctl --user start vapor98se-taskbar`. The next session or theme activation also starts it. For diagnostics use `journalctl --user -b -u vapor98se-taskbar` and `python3 -B ~/.local/share/vapor98se-kit/checks/taskbar.py`.

## Desktop and window controls

On the Odyssey G91F, each workspace starts with a **2,880 px center** and **1,120 px on each side** before borders and gaps. The first regular window stays centered. New tiles alternate left and right, stacking vertically on each side. Closing the center promotes a helper. Floating dialogs, Control Panel, Dell Music and full-screen apps are independent of this layout.

For a single supported physical output, the installer selects the fastest advertised 5120 × 1440 mode. In VirtualBox with one Virtual-1 output, it requests 5120 × 1440 at 60 Hz. Other display setups keep their current modes.

- Click **Wallpapers**, type **Memphis** in the list and select **Memphis Beta (Pixel)** for fine dithering and green palms or **Memphis Beta** for the smooth blue scene. Choose **Fill**, then **OK**. **Skyline** restores the original blue cloud collage. **Orbit** gives a closer view. Two optional variations marked **Amiga** feature a graphite laptop.
- On a widget, **Minimize** rolls it up to its title, **Maximize** expands it within its side and **Close** hides it. Click the same size button again to restore it.
- Open **Control Panel** and click a widget to hide or restore it. Use **Restore All**, **Minimize All** or **Close All** for the whole desktop. On smaller displays without the shortcut, run `systemctl --user kill --kill-whom=main -s USR1 vapor98se-widgets.service`.
- **Tasks** saves entries locally in `~/.local/state/vapor98se-widgets/todo.json`.

## Display Properties

Click **Wallpapers** on the SE desktop to open the 404 × 448 pixel property sheet. On smaller monitors you can run `python3 -B ~/.local/share/vapor98se-kit/widgets/display.py`. The applet starts on the current wallpaper. Press **Home** in the list to see the classic teal screen. Use the arrows or type a name to select a picture. **Browse** and drag-and-drop accept local files. For additional permanent choices, put pictures in `~/.config/omarchy/backgrounds/vapor98se/`.

**Memphis Beta (Pixel)** uses one-pixel dithering with **Fill** and **Effects → None**. Applying it takes a few seconds. FFmpeg renders once at the widest monitor's resolution and then exits. The saved result also works offline. If you change monitor resolution, run `bash ~/.local/share/vapor98se-kit/install.sh memphis-pixel` to render it again. Selecting the raw file in another wallpaper chooser bypasses this step.

The CRT previews your selection. **Fill** uses Omarchy's normal crop and keeps video playback. **Center**, **Tile**, **Stretch** and **Fit** use your widest display's resolution. With **(None)** selected, use **Pattern** or the **Appearance** tab to design a desktop. **Effects** adds an optional tint, dimming or scan lines to still images.

**Apply** saves changes and keeps the window open. **OK** saves and closes. **Cancel**, **Esc** and **X** discard changes since the last Apply. The applet uses `omarchy-theme-bg-set` and stores rendered backgrounds in `~/.local/state/vapor98se/display/`. It leaves source images intact.

**Ctrl+Tab** cycles through the pages. **Screen Saver** previews or toggles Omarchy's screen saver. **Web** reads a local picture from a local HTML file and ignores scripts and remote content. **Settings** shows the detected output, resolution and refresh rate. **F1** opens help. The native Omarchy menus and other themes retain their own wallpaper controls.

## Dell Music

Click **My Music**, the album cover or **Open Library**. Use **Ctrl+F** to find a track, artist or album. **Enter** plays the first match. **Ctrl+Space** toggles playback and **F5** rescans. Drag the slider to seek. Closing the browser leaves playback running.

SE reads the existing read-only share at `/mnt/dell-music`. It neither mounts the share nor writes to the server. It refreshes the library every five minutes. The index and artwork stay on this machine under `~/.local/state/vapor98se-music` and `~/.cache/vapor98se-widgets`.

The player tries embedded covers and nearby images first. If both are absent, it uses artist and album tags to look up art through MusicBrainz and the Cover Art Archive. To disable online lookups, set `online_art = false` in `~/.config/vapor98se/music.toml` and run `systemctl --user restart vapor98se-music.service` while SE is active.

## Troubleshooting

If the library is empty, check that `/mnt/dell-music` is accessible and press **F5**. If panels overlap after switching themes, run `systemctl --user restart vapor98se-sync.service`. For startup errors, check `hyprctl configerrors` and `journalctl --user -b -u vapor98se-sync -u vapor98se-widgets -u vapor98se-music`. The installer attempts to restore the preceding theme if activation fails. You can also choose it from Omarchy's theme menu.

See [credits](NOTICE.md) and [artwork prompts](ARTWORK.md).
