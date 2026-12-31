#!/usr/bin/env bash
# Run after copying the new local theme and before omarchy-theme-set vapor98se.
set -euo pipefail
cd -- "$(dirname -- "$0")"
data="$HOME/.local/share/vapor98se-extras"
theme="$HOME/.config/omarchy/themes/vapor98se"
plugin="$HOME/.config/nvim/lua/plugins/zz-vapor98se.lua"
files=(start.bash starship.toml fetch.jsonc horizon.txt dashboard.lua banner.png foot.ini)
fail() { printf '%s\n' "$*" >&2; exit 1; }

# The manifest is scoped to these filenames. Never follow links on update
# or read file paths to remove from a mutable manifest.
if [[ -L $data || ( -e $data && ( ! -f $data/.managed || -L $data/.managed ) ) ]]; then
  fail "Unmanaged extras path, leaving $data alone."
fi
unchanged() {
  local name=$1 path=$2 hash
  [[ -f $path && ! -L $path && -f $data/.managed ]] || return 1
  hash=$(sha256sum -b < "$path")
  grep -Fqx "${hash%% *} *$name" "$data/.managed"
}

case ${1:-install} in
  install)
    [[ -f $theme/colors.toml && ! -L $theme && ! -e $theme/.git ]] ||
      fail "Copy the local vapor98se theme to $theme first."
    for name in "${files[@]}"; do
      if [[ -e $data/$name || -L $data/$name ]]; then
        unchanged "$name" "$data/$name" || fail "Keeping edited file $data/$name."
      fi
      [[ $name == foot.ini || -s $name ]] || fail "Missing extras asset $name."
    done
    if [[ -e $theme/foot.ini || -L $theme/foot.ini ]]; then
      unchanged foot.ini "$theme/foot.ini" || fail "Keeping existing $theme/foot.ini."
    fi

    # Render only the new theme's include. Foot keeps its own font, padding,
    # shortcuts and other user settings outside this file.
    [[ $HOME != *[\'\"\\]* && $HOME != *$'\n'* && $HOME != *$'\r'* ]] ||
      fail "Cannot quote this home path safely in foot.ini."
    stage=$(mktemp -d)
    trap 'for item in "${files[@]}" .managed; do
            if [[ -f $stage/$item ]]; then unlink "$stage/$item"; fi
          done
          rmdir "$stage"' EXIT
    install -m644 start.bash fetch.jsonc horizon.txt dashboard.lua banner.png "$stage/"
    while IFS= read -r line || [[ -n $line ]]; do
      if [[ $line == home_symbol\ =* ]]; then
        printf "home_symbol = '%s'\n" "$HOME"
      else
        printf '%s\n' "$line"
      fi
    done < starship.toml > "$stage/starship.toml"
    rcfile="$data/start.bash"
    if [[ $rcfile == *[[:space:]]* ]]; then rcfile="\"$rcfile\""; fi
    {
      printf '[main]\nshell=/usr/bin/bash --rcfile %s -i\n\n' "$rcfile"
      # Omarchy selects its light variant for this theme. DOS-style terminals
      # retain a black background in either Foot color scheme.
      for scheme in dark light; do
        printf '[colors-%s]\n' "$scheme"
        cat <<'INI'
background=000000
alpha=0.82
foreground=C0C0C0
selection-background=000080
selection-foreground=FFFFFF
regular0=141A24
regular1=FF622C
regular2=4BC97A
regular3=EACE4E
regular4=319ADA
regular5=69A3F3
regular6=00CBCD
regular7=C0C0C0
bright0=808080
bright1=FF7844
bright2=70E69B
bright3=FFFF9F
bright4=7BCAFF
bright5=A3D7FF
bright6=ABFFFF
bright7=FFFFFF
INI
      done
    } > "$stage/foot.ini"
    (cd "$stage" && sha256sum -b "${files[@]}" > .managed)
    mkdir -p "$data"
    (cd "$stage" && install -m644 "${files[@]}" .managed "$data/")
    install -m644 "$data/foot.ini" "$theme/foot.ini"

    if [[ -f $HOME/.config/nvim/lua/config/lazy.lua && -d ${plugin%/*} ]]; then
      if [[ ! -e $plugin && ! -L $plugin ]]; then
        ln -s "$data/dashboard.lua" "$plugin"
      elif [[ $(readlink "$plugin" || :) != "$data/dashboard.lua" ]]; then
        printf 'Keeping existing %s.\n' "$plugin"
      fi
    fi
    ;;
  remove)
    [[ -f $data/.managed ]] || exit 0
    if [[ $(readlink "$plugin" || :) == "$data/dashboard.lua" ]]; then
      unlink "$plugin"
    fi
    if [[ ! -L $theme ]] && unchanged foot.ini "$theme/foot.ini"; then
      unlink "$theme/foot.ini"
    fi
    for name in "${files[@]}"; do
      if unchanged "$name" "$data/$name"; then unlink "$data/$name"; fi
    done
    if [[ -z $(find "$data" -mindepth 1 ! -name .managed -print -quit) ]]; then
      unlink "$data/.managed"
      rmdir "$data"
    else
      printf 'Kept locally edited files in %s.\n' "$data"
    fi
    ;;
  *) fail 'Usage: bash extras/install.sh [install|remove]' ;;
esac
