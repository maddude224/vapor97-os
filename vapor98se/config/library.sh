#!/usr/bin/env bash
set -eu
if [[ $(<"$HOME/.local/state/omarchy/current/theme.name") != vapor98se ]]; then
  notify-send "Dell Music 98 SE" "Select Vapor98SE in Omarchy first. The original Dell Music launcher is unchanged."
  exit 0
fi
systemctl --user start vapor98se-music.service
exec /usr/bin/python3 -B "$HOME/.local/share/vapor98se-kit/widgets/picker.py"
