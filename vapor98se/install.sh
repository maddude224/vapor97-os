#!/usr/bin/env bash
# Standalone user install for the Lua-based Omarchy 4 desktop.
set -euo pipefail
cd -- "$(dirname -- "$0")"
export OMARCHY_PATH=${OMARCHY_PATH:-/usr/share/omarchy}
export PATH="$OMARCHY_PATH/bin:$PATH"
cfg="$HOME/.config"
current="$HOME/.local/state/omarchy/current/theme.name"
state="$HOME/.local/state/vapor98se"
theme="$cfg/omarchy/themes/vapor98se"
kit="$HOME/.local/share/vapor98se-kit"
units="$cfg/systemd/user"
launcher="$HOME/.local/share/applications/vapor98se-music.desktop"
bar_unit=vapor98se-taskbar.service
unit_names=(vapor98se-sync.path vapor98se-sync.service vapor98se-widgets.service vapor98se-music.service "$bar_unit")
bar_files=(widgets/{taskbar,bar_face,start_face,bar_system,bar_popups}.py "config/$bar_unit")
display_files=(widgets/{display,display_face,display_type,display_patterns,display_background,display_controls}.py
               widgets/display-pixel.sh checks/display.py widgets/desktop.py theme/hyprland.lua
               "${bar_files[@]}" config/sync.sh checks/taskbar.py
               README.md NOTICE.md ARTWORK.md install.sh
               theme/backgrounds/0-memphis{,-pixel}.png)
die() { printf '%s\n' "$*" >&2; exit 1; }
service() { systemctl --user "$@"; }
usage() {
  cat <<'HELP'
Run in an Omarchy 4 terminal as your desktop user.
  bash install.sh                    Install or update SE, keep the current theme and wallpaper
  bash install.sh taskbar            Update and start the Windows Memphis bar on active Vapor98SE
  bash install.sh memphis            Update and select the original Memphis on active Vapor98SE
  bash install.sh memphis-pixel      Update and select the pixel edition on active Vapor98SE
  bash install.sh activate           Install if needed, switch to Vapor98SE
  bash install.sh activate --bottom  Also move the native bar while Vapor98SE is active
  bash install.sh status             Show the active theme and service state
  bash install.sh restore            Return to the preceding theme and bar position
  bash install.sh remove             Restore and archive the separate installation
HELP
}
action=${1:-install}
case "$action" in
  -h|--help|help) usage; exit ;;
  install|taskbar|memphis|memphis-pixel|activate|restore|remove|status) ;;
  *) usage >&2; exit 2 ;;
esac
if (( $# > 1 )) && [[ $action != activate || $2 != --bottom || $# != 2 ]]; then
  usage >&2
  exit 2
fi
[[ $EUID != 0 && -s $current && -f $cfg/hypr/hyprland.lua && -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]] ||
  die 'Use your regular account in a running Omarchy 4 Hyprland session.'
[[ ! -L $state && ! -L $kit && ! -L $theme && ! -L $cfg/vapor98se ]] || die "A Vapor98SE path is a link. No changes made."
for bin in omarchy-theme-set omarchy-bar hyprctl systemctl flock jq; do
  command -v "$bin" >/dev/null || die "Missing $bin. Use Omarchy 4 with the native shell."
done
installed() {
  [[ -f $state/installed && ! -L $state/installed && $(<"$state/installed") == 'vapor98se-1' ]]
}
require_install() {
  installed && [[ -f $kit/config/sync.sh && -f $theme/colors.toml ]] ||
    die 'No complete Vapor98SE installation found.'
}
upgrade_display() {
  # Only an external installer can update the kit. Running the installed copy
  # to activate the theme should never treat local edits as an update.
  [[ ! install.sh -ef $kit/install.sh ]] || return 0
  local backup f
  backup=$(python3 -IB - "$kit" "$state" "$theme" "$current" "$units" "$bar_unit" "${display_files[@]}" <<'PY'
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, mkdtemp
import shutil, sys

kit, state, theme, current, units = map(Path, sys.argv[1:6])
bar_unit, *files = sys.argv[6:]
wallpapers = [name for name in files if name.startswith("theme/backgrounds/")]
manifest = state / "display.sha256"
# Original SE release, before display.sha256 was introduced.
known = {
    "install.sh": "a3ce89a3ca4ab15f38114b28c9d939330d32d9ff490191d961ff23984de5a0b7",
    "README.md": "ee2f3792b06d7d2298275da37a70cbd50654731d9e1a4aa1b8cfc5d4713936c9",
    "NOTICE.md": "5c5c9d5e17b1ad1ae35f54b072c9cbd73a3f1c1fd0ed17ba88ed27dcd44fc435",
    "widgets/desktop.py": "eb091ddd6088a19383e105c0e50ba4631605fa11f1395edce8b4b46775d03ace",
    "theme/hyprland.lua": "8330f9c6ad981986765266869b8b790cbdf596e803ac02d8244f47a46c85d3aa",
}
def check(path):
    if path.is_symlink() or path.parent.is_symlink() or (path.exists() and not path.is_file()):
        sys.exit(f"Keeping unexpected path {path}.")

check(manifest)
if manifest.exists():
    known = {name: digest for digest, name in (line.split() for line in manifest.read_text().splitlines())}
# Both previous releases shipped this document outside the display manifest.
known.setdefault("ARTWORK.md", "97c340ad1369806508c0b200b1ec767cade3870798e76813741c0d4477f9cd63")
# Earlier versions shipped the theme switcher outside this manifest.
known.setdefault("config/sync.sh", "cf3d0b4ec6bdd91031f7c92b7a728f46da3f1c53ae2c1fc20225d23156f16d36")
changes = {}
def plan(name, dest, required=True):
    check(dest)
    data = Path(name).read_bytes()
    if dest.exists():
        old = dest.read_bytes()
        if old == data:
            return
        if sha256(old).hexdigest() != known.get(name):
            sys.exit(f"Keeping locally edited {dest}. No files updated.")
    elif required and name in known:
        sys.exit(f"Incomplete SE installation. Missing {dest}.")
    if not dest.parent.is_dir():
        sys.exit(f"Missing destination folder {dest.parent}. No files updated.")
    changes[dest] = data

for name in files:
    plan(name, kit / name)
plan("config/" + bar_unit, units / bar_unit)

# Keep the monitor and VM settings appended to the theme during installation.
lua = "theme/hyprland.lua"
old, new = (kit / lua).read_bytes(), Path(lua).read_bytes()
targets = [theme / "hyprland.lua"]
live = current.parent / lua
if current.read_text().strip() == "vapor98se" and live.resolve() != targets[0].resolve():
    targets.append(live)
for dest in targets:
    check(dest)
    # Omarchy stages a separate live copy. Do not change the active selection.
    for wallpaper in wallpapers:
        plan(wallpaper, dest.parent / Path(wallpaper).relative_to("theme"), required=False)
    data = dest.read_bytes()
    if data.startswith(new):
        continue
    if not data.startswith(old):
        sys.exit(f"Keeping locally edited {dest}. No files updated.")
    changes[dest] = new + data[len(old):]

if not changes:
    sys.exit(0)
backup = Path(mkdtemp(dir=state, prefix="before-display-"))
for dest in [*changes, manifest]:
    if dest.exists():
        saved = backup / dest.relative_to(Path.home())
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest, saved)
changes[manifest] = "".join(
    f"{sha256(Path(name).read_bytes()).hexdigest()}  {name}\n" for name in files
).encode()
for dest, data in changes.items():
    with NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        f.write(data)
    tmp = Path(f.name)
    tmp.chmod(0o755 if dest == kit / "install.sh" else 0o644)
    tmp.replace(dest)
print(backup)
PY
  )
  if [[ -z $backup ]]; then
    echo "Vapor98SE is up to date."
    return 0
  fi
  echo "Updated Vapor98SE. Previous files saved in $backup"
  echo "Reopen Display Properties if it was open during the update."
  # Reload the user manager on first install of the unit or when it changes.
  local saved_kit="$backup/.local/share/vapor98se-kit"
  if [[ -f $saved_kit/config/$bar_unit || -f $backup/.config/systemd/user/$bar_unit ]] ||
     ! grep -Fq "  config/$bar_unit" "$backup/.local/state/vapor98se/display.sha256" 2>/dev/null; then
    service daemon-reload
  fi
  if [[ $(<"$current") == vapor98se ]]; then
    for f in "${bar_files[@]}"; do
      if [[ -f $saved_kit/$f ]]; then
        service try-restart "$bar_unit"
        break
      fi
    done
  fi
  if [[ $(<"$current") == vapor98se && -f $saved_kit/theme/hyprland.lua ]]; then
    hyprctl reload >/dev/null
  fi
  if [[ $(<"$current") == vapor98se && -f $saved_kit/widgets/desktop.py ]]; then
    if service is-active --quiet vapor98se-widgets.service; then
      service restart vapor98se-widgets.service
    fi
  fi
}
prepare() {
  local f device monitor="" p
  for f in "${display_files[@]}"; do
    [[ -f $f && -s $f && ! -L $f ]] || die "Missing or linked $f. Extract the full archive first."
  done
  if installed; then
    require_install
    upgrade_display
    if [[ $(<"$current") == vapor98se ]]; then
      service start "$bar_unit"
    fi
    return
  fi
  for f in "$kit" "$theme" "$state" "$launcher" "$HOME/.local/share/vapor98se-extras" "${unit_names[@]/#/$units/}"; do
    [[ ! -e $f && ! -L $f ]] || die "Keeping existing $f. Choose a clean Vapor98SE destination."
  done
  [[ $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die 'This installer expects a standard Linux home path.'
  [[ ! -L $cfg/vapor98se/music.toml ]] || die "Leaving existing music config link untouched."
  for f in config/{sync.sh,music.toml,native-mode.jq,library.sh,vapor98se-music.desktop} \
           "${unit_names[@]/#/config/}" theme/{colors.toml,shell.toml,hyprland.lua} \
           theme/backgrounds/{0-skyline,1-orbit,2-skyline-amiga,3-orbit-amiga}.png \
           extras/{banner.png,install.sh,start.bash,starship.toml,horizon.txt,fetch.jsonc,dashboard.lua} \
           widgets/{idle.png,icons.py,chrome.py,clouds.jpg,panels.py,picker.py,widgets.py,desktop.py,music.py,albumart.py,style.css,vapor98se-media} \
           checks/{windows.sh,music.py} README.md NOTICE.md LICENSE ARTWORK.md; do
    [[ -s $f ]] || die "Missing $f. Extract the full archive first."
  done
  local -a need=()
  for p in python-gobject python-cairo gtk4-layer-shell python-psutil python-numpy libpulse \
           playerctl mpv mpv-mpris python-mutagen python-pillow fastfetch imagemagick ffmpeg foot; do
    if ! pacman -Qq "$p" >/dev/null 2>&1; then need+=("$p"); fi
  done
  if (( ${#need[@]} )); then sudo pacman -S --needed "${need[@]}"; fi
  device=$(systemd-detect-virt || true)
  if [[ $device == oracle ]]; then
    if hyprctl -j monitors | jq -e 'length == 1 and .[0].name == "Virtual-1"' >/dev/null; then
      monitor='hl.monitor({output="Virtual-1",mode="5120x1440@60",position="0x0",scale=1})'
    fi
  elif [[ $device == none ]]; then
    monitor=$(hyprctl -j monitors | jq -r -f config/native-mode.jq)
  fi
  mkdir -p "$units" "${launcher%/*}" "$cfg/vapor98se" "$theme/backgrounds" "$kit" "$state"
  chmod 700 "$state"
  install -m644 theme/*.toml theme/hyprland.lua "$theme/"
  install -m644 theme/backgrounds/*.png "$theme/backgrounds/"
  if [[ -n $monitor ]]; then
    printf '\n%s\n%s\n' "$monitor" 'hl.env("GDK_SCALE", "1")' >> "$theme/hyprland.lua"
    if [[ $device == oracle ]]; then
      printf '%s\n' 'hl.config({animations={enabled=false}})' >> "$theme/hyprland.lua"
    fi
  fi
  # Only our new local theme and kit receive files. Keep the existing
  # system's early VirtualBox rendering fix and all user dotfiles intact.
  install -m644 README.md NOTICE.md LICENSE ARTWORK.md "$kit/"
  install -m755 install.sh "$kit/"
  for f in theme theme/backgrounds widgets config extras checks; do
    mkdir -p "$kit/$f"
    find "$f" -maxdepth 1 -type f -exec install -m644 -t "$kit/$f" -- {} +
  done
  chmod 755 "$kit/widgets/vapor98se-media"
  for f in "${unit_names[@]}"; do install -m644 "config/$f" "$units/"; done
  if [[ ! -e $cfg/vapor98se/music.toml ]]; then
    install -m644 config/music.toml "$cfg/vapor98se/music.toml"
  fi
  sed "s|@KIT@|$kit|g" config/vapor98se-music.desktop >"$launcher"
  bash "$kit/extras/install.sh"
  sha256sum "${display_files[@]}" > "$state/display.sha256"
  cp -- "$current" "$state/previous"
  printf '%s\n' vapor98se-1 > "$state/installed"
  service daemon-reload
  service enable --now vapor98se-sync.path
  echo "Installed Vapor98SE in $theme"
}
restore() {
  require_install
  if [[ $(<"$current") == vapor98se ]]; then
    local previous
    previous=$(<"$state/previous")
    [[ -n $previous && $previous != vapor98se && $previous =~ ^[a-zA-Z0-9._-]+$ ]] || die "No previous theme recorded."
    omarchy-theme-set "$previous" || return 1
    [[ $(<"$current") == "$previous" ]] || return 1
    hyprctl reload >/dev/null || return 1
  fi
  bash "$kit/config/sync.sh" || return 1
  echo "Active theme is $(<"$current")."
}
activate() {
  local errors
  errors=$(hyprctl configerrors)
  [[ -z $errors ]] || die "Resolve existing Hyprland errors before switching. $errors"
  if [[ ${1:-} == --bottom ]]; then
    touch "$state/bottom"
  elif [[ -e $state/bottom && $(<"$current") != vapor98se ]]; then
    unlink "$state/bottom"
  fi
  if [[ $(<"$current") != vapor98se ]]; then
    cp -- "$current" "$state/previous"
    omarchy-theme-set vapor98se || return 1
    [[ $(<"$current") == vapor98se ]] || return 1
  fi
  hyprctl reload >/dev/null || return 1
  bash "$kit/config/sync.sh" || return 1
  sleep 2
  errors=$(hyprctl configerrors) || return 1
  if [[ -n $errors ]]; then echo "$errors" >&2; return 1; fi
  service is-active --quiet vapor98se-music.service || return 1
  service is-active --quiet vapor98se-widgets.service || return 1
  service is-active --quiet "$bar_unit" || return 1
  echo "Vapor98SE is active. Open a fresh Foot terminal for the new prompt."
}
remove_installation() {
  restore
  service disable --now vapor98se-sync.path
  service stop vapor98se-sync.service vapor98se-widgets.service vapor98se-music.service
  # An old SE installation may be removed with the newer portable installer.
  if [[ -f $kit/config/$bar_unit ]]; then service stop "$bar_unit"; fi
  bash "$kit/extras/install.sh" remove
  local archive f
  archive=$(mktemp -d "$HOME/.local/state/vapor98se-archive-XXXXXXXX")
  cd "$HOME"
  for f in "$launcher" "${unit_names[@]/#/$units/}"; do
    if [[ $f == "$units/$bar_unit" && ! -f $kit/config/$bar_unit ]]; then continue; fi
    if [[ -e $f || -L $f ]]; then mv -- "$f" "$archive/"; fi
  done
  mv -- "$theme" "$archive/theme"
  mv -- "$state" "$archive/state"
  service daemon-reload
  echo "Archived Vapor98SE in $archive. Music settings, cache and tasks are preserved."
  # Release the open installer file before moving its own directory.
  exec mv -- "$kit" "$archive/kit"
}
case $action in
  install) prepare; echo 'To switch later, run bash ~/.local/share/vapor98se-kit/install.sh activate' ;;
  taskbar)
    require_install
    [[ $(<"$current") == vapor98se ]] || die 'Activate Vapor98SE before starting the Memphis taskbar.'
    prepare
    service is-active --quiet "$bar_unit" || die 'Check journalctl --user -u vapor98se-taskbar.service.'
    echo 'Windows Memphis taskbar started.' ;;
  memphis|memphis-pixel)
    require_install
    [[ $(<"$current") == vapor98se ]] || die 'Activate Vapor98SE before selecting Memphis.'
    if [[ $action == memphis ]]; then
      command -v omarchy-theme-bg-set >/dev/null || die 'Missing omarchy-theme-bg-set.'
    fi
    prepare
    selected="${current%/*}/theme/backgrounds/0-$action.png"
    [[ $(<"$current") == vapor98se && -s $selected && ! -L $selected ]] ||
      die 'Memphis is unavailable on the current desktop.'
    if [[ $action == memphis-pixel ]]; then
      python3 -B "$kit/widgets/display_background.py" --memphis-pixel
    else
      omarchy-theme-bg-set "$selected"
    fi
    echo "Selected ${selected##*/}." ;;
  activate)
    prepare
    if ! activate "${2:-}"; then
      echo "Activation failed. Restoring the preceding selection." >&2
      restore || die 'Automatic restore failed. Select the preceding theme from the Omarchy menu.'
      exit 1
    fi ;;
  restore) restore ;;
  remove) remove_installation ;;
  status)
    printf 'Current theme is %s\n' "$(<"$current")"
    installed || die "Vapor98SE is not installed."
    service is-active vapor98se-sync.path vapor98se-widgets.service vapor98se-music.service "$bar_unit" || :
    ;;
esac
