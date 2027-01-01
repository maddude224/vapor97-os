# A Bash --rcfile for this theme only. A long-running Foot server may open
# one more terminal with its old settings after the theme has changed.
if [[ ! -r $HOME/.local/state/omarchy/current/theme.name ||
      $(<"$HOME/.local/state/omarchy/current/theme.name") != vapor98se ||
      $- != *i* || ! -t 1 || -z ${WAYLAND_DISPLAY:-} || -n ${SSH_CONNECTION:-} ||
      -n ${TMUX:-} || -n ${BASH_EXECUTION_STRING:-} || ${TERM:-} == linux ]]; then
  [[ ! -r $HOME/.bashrc ]] || source "$HOME/.bashrc"
  return 0
fi

# Read the user's normal aliases, Omarchy initialization and shell settings.
# Skip just the exact legacy greeting line for this process, never edit the file.
_v98se_old='if [[ -r "$HOME/.local/share/g91f-extras/start.bash" ]]; then source "$HOME/.local/share/g91f-extras/start.bash"; fi # GitS G91F'
if [[ -z ${STARSHIP_CONFIG:-} || $STARSHIP_CONFIG == "$HOME/.local/share/g91f-extras/starship.toml" ]]; then
  export STARSHIP_CONFIG="$HOME/.local/share/vapor98se-extras/starship.toml"
fi
if [[ -r $HOME/.bashrc ]]; then
  if grep -Fqx "$_v98se_old" "$HOME/.bashrc"; then
    source <(grep -Fvx "$_v98se_old" "$HOME/.bashrc")
  else
    source "$HOME/.bashrc"
  fi
fi
unset _v98se_old

_v98se_greet() {
  local data="$HOME/.local/share/vapor98se-extras" parent= row n=0
  local -a inks=(231 195 159 117 75 39 33 27)
  (( ${COLUMNS:-0} >= 32 && ${LINES:-0} >= 12 )) || return 0

  if (( COLUMNS >= 80 && LINES >= 26 )); then
    local label url
    while read -r label url; do
      printf '  • \033[34m▣\033[0m \033[1m%-14s\033[0;4;94m%s\033[0m\n' "$label" "$url"
    done <<'LINKS'
Issues https://github.com/omacom/omarchy/issues
Documentation https://omarchy.org/manual/
Plugins https://plugins.omarchy.org/
Themes https://themes.omarchy.org/
LINKS
  fi

  [[ ! -r /proc/$PPID/comm ]] || read -r parent < "/proc/$PPID/comm"
  # GTK4 VTE builds without sixel still use the original Fastfetch config.
  # Reserve its logo cells with invisible Braille blanks. Each line identifies
  # its own image row so scrolling and clearing the terminal work normally.
  if [[ ${VAPOR98SE_BANNER:-} == native && -s $data/banner.png ]] &&
      (( COLUMNS >= 76 && LINES >= 22 )) && command -v fastfetch >/dev/null; then
    local logo=
    for ((n=1; n<=16; ++n)); do
      printf -v row '\u2800%*s\u2800%*s\u2800' "$n" '' "$((35-n))" ''
      logo+="$row"$'\n'
    done
    # Fastfetch sees the Python host process. Supply the actual terminal and
    # initial font names in memory, keeping the shared config unchanged.
    sed 's/"type": "terminal",/"type": "terminal", "format": "MS-DOS Prompt (VTE)",/;
         s/"type": "terminalfont",/"type": "custom", "format": "Memphis Taskbar Mono Bold",/' \
        "$data/fetch.jsonc" |
      fastfetch --config - --logo-type data-raw --logo "${logo%$'\n'}" 2>/dev/null && return 0
    n=0
  fi
  if (( COLUMNS >= 80 && LINES >= 22 )) &&
      [[ $parent == foot* || ${TERM:-} == foot* ]] &&
      [[ -s $data/banner.png ]] &&
      command -v fastfetch >/dev/null && command -v magick >/dev/null &&
      fastfetch --config "$data/fetch.jsonc" --logo-type sixel 2>/dev/null; then
    return 0
  fi

  # Small tiles and terminals without sixel support need only Bash and UTF-8.
  if (( COLUMNS >= 60 && LINES >= 17 )) && [[ -r $data/horizon.txt ]]; then
    while IFS= read -r row || [[ -n $row ]]; do
      printf ' \033[38;5;%dm%s\033[0m\n' "${inks[n]:-45}" "$row"
      (( ++n ))
    done < "$data/horizon.txt"
  else
    printf ' \033[1;97mV A P O R\033[94m  9 8\033[96m  S E\033[0m\n'
  fi
  printf ' \033[38;2;16;132;208m●  \033[38;2;42;149;223m●  \033[38;2;81;173;240m●  \033[38;2;115;197;255m●  \033[38;2;155;218;255m●  \033[38;2;201;236;255m●  \033[38;2;255;255;255m●\033[0m\n'
  printf ' \033[1;37m%.13s@%.14s\033[0m\n' "${USER:-user}" "${HOSTNAME:-omarchy}"
  printf ' \033[34m\033[0m - Bash %s.%s\n' "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"
}
_v98se_greet || :
unset -f _v98se_greet
unset VAPOR98SE_BANNER
