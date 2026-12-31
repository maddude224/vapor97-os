# Vapor97 OS — Memphis Edition

**v0.1 · Concept preview** &nbsp; / &nbsp; Omarchy 4 · Hyprland · 32:9

![Memphis Edition artwork with a marble bust, blue figure, palm trees and a four-color flag above the surf](vapor98se/theme/backgrounds/0-memphis-pixel.png)

Vapor97 OS is a desktop theme for Omarchy Linux. It puts a 1990s Start menu on a blue vaporwave beach and keeps your main window in the middle of an ultrawide screen. It runs inside an existing Hyprland session.

This first preview was tested in VirtualBox at **5120 × 1440**. The physical target is the Samsung Odyssey G91F. Other monitor layouts and hardware still need testing.

## Take a tour

| Try this | What happens |
| --- | --- |
| Press **Ctrl+Esc** | The Start menu slides up. Browse **Programs → All Programs** to launch an installed app. |
| Open three tiled windows | The first gets the center 56.25% of the screen. The next two take the left and right sides. Further windows stack on the sides. |
| Click **Show Desktop** twice | Visit an empty workspace, then return to your original layout. |
| Click the speaker or clock | Adjust volume, mute audio or browse the calendar. |
| Open **Wallpapers** | Preview the smooth beach, pixel edition and earlier backgrounds in Display Properties. |

## Try v0.1

Use a regular user account in a running **Omarchy 4 session with Lua Hyprland**. Read [the installer](vapor98se/install.sh) first. It can ask for sudo to install missing packages. Activation changes the session theme, reserves 28 pixels at the bottom of the widest display and hides the native bar. The Omarchy dock retracts to the edge. On a single VirtualBox output named `Virtual-1`, the installer requests 5120 × 1440 at 60 Hz.

```sh
git clone --branch v0.1 --depth 1 https://github.com/maddude224/vapor97-os.git
cd vapor97-os
bash vapor98se/install.sh activate
bash vapor98se/install.sh memphis-pixel
```

The installer uses the original **Vapor98 SE** theme ID and service names to keep existing installations compatible. Use `bash vapor98se/install.sh` to stage the theme without switching, or `bash vapor98se/install.sh taskbar` to update an active SE installation.

### Return to your previous desktop

```sh
bash ~/.local/share/vapor98se-kit/install.sh restore
```

To restore only the stock bar for the current session, use `systemctl --user stop vapor98se-taskbar`. The [desktop guide](vapor98se/README.md) covers service controls, archiving the installation, wallpapers and music.

## Optional music library

The music app expects an existing read-only mount at `/mnt/dell-music`. Set your own path in `~/.config/vapor98se/music.toml`. The kit includes no server credentials and does not mount a share. When embedded and nearby artwork are missing, the default online lookup sends artist and album tags to MusicBrainz and fetches art from the Cover Art Archive. Set `online_art = false` to keep lookups local.

## Build and check

Use Python 3.12 or newer to build `Vapor98SE.run` and `vapor98se.tar.gz` from the source tree. Run the checks in Omarchy with the theme dependencies installed.

```sh
python3 -B vapor98se/build.py
python3 -B vapor98se/checks/taskbar.py
python3 -B vapor98se/checks/display.py
```

## Credits

This is an unofficial fan project. Parts of the widgets and player adapt [electrocrem/gits](https://github.com/electrocrem/gits) under its [MIT license](vapor98se/LICENSE). See [credits](vapor98se/NOTICE.md) and [artwork notes](vapor98se/ARTWORK.md) for the reference material and artwork. The upstream license covers the upstream code. Third-party names, logos and reference graphics remain with their owners.
