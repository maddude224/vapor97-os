#!/usr/bin/env bash
# Called by systemd after theme changes, by the login hook and by the installer.
set -euo pipefail
export OMARCHY_PATH=${OMARCHY_PATH:-/usr/share/omarchy}
export PATH="$OMARCHY_PATH/bin:$PATH"
dir="$HOME/.local/state/vapor98se"
name="$HOME/.local/state/omarchy/current/theme.name"
[[ -s $dir/installed && -s $name ]] || exit 0
exec 8>"$dir/sync.lock"
flock -w 20 8
read -r current < "$name"
[[ -n $current ]] || exit 0
service() { systemctl --user "$@"; }
v1="$HOME/.local/state/vapor98"
v1_unit="$HOME/.config/systemd/user/vapor98-sync.service"
skin="$HOME/.local/share/vapor98se-kit/widgets/lock_skin.py"
kit_saver="$HOME/.local/share/vapor98se-kit/widgets/saver_config.py"
widgets="$HOME/.local/share/vapor98se-kit/widgets"
editor="$HOME/.local/share/vapor98se-kit/widgets/notepad_default.py"

if [[ $current == vapor98se ]]; then
  # Wait for the first edition to release the bar and original services.
  if [[ -f $v1_unit && -e $v1/active ]]; then
    service start vapor98-sync.service
    [[ $(<"$name") == vapor98se ]] || exit 0
  fi
  # Record which services to resume, only on transition. Repeat at login
  # in case the old two-second startup hook has started them again.
  touch "$dir/active"
  for item in music widgets; do
    if service is-active --quiet "g91f-$item.service"; then
      touch "$dir/resume-$item"
    fi
  done
  for item in widgets music; do
    if [[ -e $dir/resume-$item && -e $HOME/.config/systemd/user/g91f-$item.service ]]; then
      service stop "g91f-$item.service"
    fi
  done
  if [[ -e $dir/bottom && ! -f $dir/bar.previous ]]; then
    position=$(omarchy-bar position)
    case $position in
      top|left|right) printf '%s\n' "$position" > "$dir/bar.previous"
        omarchy-bar position bottom ;;
    esac
  fi
  python3 -B "$widgets/cursor_sync.py" on || echo "Mouse pointer start deferred." >&2
  python3 -B "$widgets/mouse_model.py" on || echo "Mouse settings deferred." >&2
  service start vapor98se-music.service vapor98se-widgets.service vapor98se-taskbar.service
  python3 -B "$editor" on || echo "Could not set Notepad as the editor." >&2
  python3 -B "$skin" on || echo "Screen saver style deferred." >&2
  python3 -B "$kit_saver" on || echo "Screen saver start deferred." >&2
else
  python3 -B "$widgets/mouse_model.py" off || echo "Mouse settings restore deferred." >&2
  python3 -B "$widgets/cursor_sync.py" off || echo "Pointer restore deferred." >&2
  python3 -B "$kit_saver" off || echo "Screen saver restore deferred." >&2
  python3 -B "$editor" off || echo "Check the previous editor preference." >&2
  python3 -B "$skin" off || echo "Screen saver restore deferred." >&2
  # The service restores the stock bar in ExecStopPost, before the previous
  # theme takes charge of the bar position.
  service stop vapor98se-taskbar.service
  if [[ -e $dir/active ]]; then
    if [[ $current == vapor98 && -f $v1_unit && -f $v1/sync.lock ]]; then
      exec 7<"$v1/sync.lock"
      flock -w 20 7
    fi
    service stop vapor98se-widgets.service vapor98se-music.service
    for item in music widgets; do
      if [[ -e $dir/resume-$item ]]; then
        if [[ -e $HOME/.config/systemd/user/g91f-$item.service ]]; then
          service start "g91f-$item.service"
        fi
      fi
    done
    # The old widgets unit Wants the player even if it had been stopped.
    if [[ -e $dir/resume-widgets && ! -e $dir/resume-music && -e $HOME/.config/systemd/user/g91f-music.service ]]; then
      service stop g91f-music.service
    fi
    for item in widgets music; do
      if [[ -e $dir/resume-$item ]]; then unlink "$dir/resume-$item"; fi
    done
    if [[ -s $dir/bar.previous ]]; then
      # Respect a position the user changed themselves while using the theme.
      if [[ $(omarchy-bar position) == bottom ]]; then
        omarchy-bar position "$(<"$dir/bar.previous")"
      fi
      unlink "$dir/bar.previous"
    fi
    unlink "$dir/active"
    if [[ $current == vapor98 && -f $v1_unit ]]; then
      exec 7<&-
      service start vapor98-sync.service
    fi
  fi
  if [[ $current =~ ^[a-zA-Z0-9._-]+$ ]]; then
    printf '%s\n' "$current" > "$dir/previous"
  fi
fi
