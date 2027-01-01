"""Vapor98 SE keyboard properties. The first listed language is the typing default."""
from dataclasses import asdict, dataclass
from functools import cache
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree


CONFIG = Path.home() / ".config/vapor98se/keyboard.lua"
_REGISTRIES = (Path("/usr/share/X11/xkb/rules/evdev.xml"),
               Path("/usr/share/xkeyboard-config-2/rules/evdev.xml"))
_HEADER = "-- Vapor98SE Keyboard "
_SHORTCUTS = {"alt_shift": ("grp:lalt_shift_toggle", "grp:lalt_lshift_toggle", "grp:alt_shift_toggle"),
              "ctrl_shift": ("grp:ctrl_shift_toggle", "grp:lctrl_lshift_toggle")}
_TOGGLES = {token for tokens in _SHORTCUTS.values() for token in tokens}
_NON_LATIN = set("af am ara bd bg by et ge gr il in iq ir kg kh kz la lk mk mm mn mv np rs "
                 "ru sy th tj ua".split())
_INTERFACE = "org.gnome.desktop.interface"
_FIELDS = ("kb_layout", "kb_variant", "kb_options", "repeat_delay", "repeat_rate")


@dataclass(frozen=True, slots=True)
class Layout:
    code: str
    variant: str = ""


@dataclass(frozen=True, slots=True)
class Settings:
    layouts: tuple[Layout, ...]
    shortcut: str
    indicator: bool
    delay: int
    rate: int
    blink: int


@cache
def _registry():
    for path in _REGISTRIES:
        try:
            root = ElementTree.parse(path)
            break
        except (OSError, ElementTree.ParseError):
            continue
    else:
        raise RuntimeError("Install xkeyboard-config to list keyboard layouts.")

    # Use the XKB language abbreviation, including variant overrides. The
    # country code alone would identify English as US and Japanese as JP.
    entries = {}
    for node in root.findall("layoutList/layout"):
        base = node.find("configItem")
        if base is None:
            continue
        code = base.findtext("name")
        name = base.findtext("description")
        if not code or not name:
            continue
        # The catalog includes a placeholder even on a stock installation
        # without a custom symbols file. That layout cannot produce a keymap.
        if code == "custom":
            locations = (Path(os.environ.get("XDG_CONFIG_HOME", Path.home()/".config"))/"xkb",
                         Path.home()/".xkb", Path("/etc/xkb"), path.parent.parent)
            if not any((folder/"symbols/custom").is_file() for folder in locations):
                continue
        for item in [base, *node.findall("variantList/variant/configItem")]:
            variant = "" if item is base else item.findtext("name")
            desc = item.findtext("description")
            if variant is None or not desc:
                continue
            # A single country can have variants in several languages.
            lang = name if desc.split(" (")[0] == name.split(" (")[0] else desc.split(" (")[0]
            lang = {"English (US)": "English (United States)",
                    "English (UK)": "English (United Kingdom)"}.get(lang, lang)
            if not variant:
                desc = {"us": "US", "gb": "United Kingdom"}.get(code, desc)
            short = (item.findtext("shortDescription") or item.findtext("languageList/iso639Id")
                     or base.findtext("shortDescription") or base.findtext("languageList/iso639Id") or code)
            letters = re.sub("[^a-zA-Z]", "", short)
            tag = (letters if len(letters) >= 2 else code)[:2].upper()
            entries[Layout(code, variant)] = (desc, lang, tag)
    if not entries:
        raise RuntimeError("No keyboard layouts found in evdev.xml.")
    options = {item.text for item in root.findall("optionList/group/option/configItem/name")}
    return entries, options


def catalog() -> list[Layout]:
    return sorted(_registry()[0], key=lambda k: (language(k), k.code, bool(k.variant), label(k)))


def label(layout: Layout) -> str:
    return _registry()[0].get(layout, (f"{layout.code} {layout.variant}".strip(),))[0]


def language(layout: Layout) -> str:
    return _registry()[0].get(layout, ("", layout.code.upper()))[1]


def badge(layout: Layout) -> str:
    return _registry()[0].get(layout, ("", "", layout.code[:2].upper()))[2]


def is_latin(layout: Layout) -> bool:
    """Match Omarchy's choice of the group used to resolve desktop shortcuts."""
    if layout.code == "rs":
        return layout.variant.startswith("latin") and not layout.variant.startswith("latinunicode")
    if layout.code == "us":
        return layout.variant not in ("chr", "rus")
    return layout.code not in _NON_LATIN


def _groups(layouts):
    # Rotate the cycle so a Latin group leads on the compositor. The order
    # reached by pressing the language shortcut still matches the dialog.
    for index, layout in enumerate(layouts):
        if is_latin(layout):
            return layouts[index:] + layouts[:index]
    raise ValueError("Keep a Latin keyboard such as English (United States) for Omarchy shortcuts.")


def _validate(settings):
    if not isinstance(settings.layouts, tuple) or not 1 <= len(settings.layouts) <= 4:
        raise ValueError("Choose between one and four keyboard layouts.")
    for k in settings.layouts:
        if (not isinstance(k, Layout) or not isinstance(k.code, str) or
                not isinstance(k.variant, str) or k not in _registry()[0]):
            raise ValueError("Choose a layout and variant installed on this computer.")
    if len(set(settings.layouts)) != len(settings.layouts):
        raise ValueError("That keyboard layout is already installed.")
    if settings.shortcut not in ("none", *_SHORTCUTS) or type(settings.indicator) is not bool:
        raise ValueError("Invalid language shortcut or taskbar setting.")
    for value, limit, what in ((settings.delay, 2000, "repeat delay"),
                               (settings.rate, 200, "repeat rate"),
                               (settings.blink, 2500, "cursor blink time")):
        if type(value) is not int or not 0 <= value <= limit:
            raise ValueError(f"Invalid {what}.")
    if 0 < settings.blink < 100:
        raise ValueError("Use a cursor blink time of at least 100 ms.")


def _run(*cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Could not run {cmd[0]}: {exc}") from exc
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip() or f"{cmd[0]} failed.")
    return result.stdout.strip()


def _query(*args):
    try:
        return json.loads(_run("hyprctl", "-j", *args))
    except json.JSONDecodeError as exc:
        raise RuntimeError("Could not read keyboard information from Hyprland.") from exc


def _command(*args):
    reply = _run("hyprctl", *args)
    if reply != "ok":
        raise RuntimeError(reply or "Hyprland did not confirm the keyboard change.")


def _snapshot():
    values = {}
    for field in _FIELDS:
        result = _query("getoption", f"input.{field}")
        kind = int if field.startswith("repeat") else str
        if not isinstance(result, dict) or type(result.get(kind.__name__)) is not kind:
            raise RuntimeError(f"Cannot read input.{field} from Hyprland.")
        value = result[kind.__name__]
        values[field] = "" if kind is str and value.lower() == "[[empty]]" else value
    return values


def _layouts(codes, variants):
    names = (codes or "us").split(",")
    parts = variants.split(",")
    return tuple(Layout(name.strip(), parts[i].strip() if i < len(parts) else "")
                 for i, name in enumerate(names))


def _shortcut(options):
    installed = set(options.split(","))
    return next((key for key, tokens in _SHORTCUTS.items() if installed.intersection(tokens)), "none")


def _toggle(shortcut):
    choices = _SHORTCUTS[shortcut]
    fallback = "grp:lalt_lshift_toggle" if shortcut == "alt_shift" else "grp:ctrl_shift_toggle"
    return next((token for token in choices if token in _registry()[1]), fallback)


def _blink():
    try:
        enabled = _run("gsettings", "get", _INTERFACE, "cursor-blink")
        time = int(_run("gsettings", "get", _INTERFACE, "cursor-blink-time"))
        if enabled in ("true", "false"):
            return enabled == "true", time
    except (RuntimeError, ValueError):
        pass  # The applet and its preview also work without GNOME schemas.
    return None


def _set_blink(before, after):
    for key, old, value in (("cursor-blink-time", before[1], after[1]),
                            ("cursor-blink", before[0], after[0])):
        if old != value:
            _run("gsettings", "set", _INTERFACE, key, str(value).lower())
    if _blink() != after:
        raise RuntimeError("Desktop cursor blink settings could not be changed.")


def _saved():
    if CONFIG.is_symlink() or CONFIG.parent.is_symlink():
        raise RuntimeError(f"Refusing to change a linked keyboard configuration at {CONFIG}.")
    try:
        with CONFIG.open(encoding="utf-8") as stream:
            header = stream.readline()
        if not header.startswith(_HEADER):
            raise ValueError("Unrecognized keyboard settings.")
        data = json.loads(header[len(_HEADER):])
        data["layouts"] = tuple(Layout(**k) for k in data["layouts"])
        settings = Settings(**data)
        _validate(settings)
        return settings
    except FileNotFoundError:
        return None
    except (KeyError, ValueError, TypeError, OSError) as exc:
        raise RuntimeError(f"Cannot read {CONFIG}: {exc}") from exc


def load() -> Settings:
    saved = _saved()
    if saved:
        return saved
    values = _snapshot()
    enabled, time = _blink() or (True, 1200)
    return Settings(_layouts(values["kb_layout"], values["kb_variant"]),
                    _shortcut(values["kb_options"]), True, values["repeat_delay"],
                    values["repeat_rate"], time if enabled else 0)


def _position(layouts):
    devices = _query("devices")
    keys = devices.get("keyboards") if isinstance(devices, dict) else None
    if not isinstance(keys, list):
        raise RuntimeError("Cannot read the keyboard list from Hyprland.")
    candidates = []
    for key in keys:
        if (not isinstance(key, dict) or not isinstance(key.get("layout"), str)
                or not isinstance(key.get("variant", ""), str)):
            continue
        groups = _layouts(key["layout"], key.get("variant") or "")
        if len(groups) == len(layouts) and set(groups) == set(layouts):
            candidates.append((groups, key))
    if not candidates:
        raise RuntimeError("The active keyboard layouts changed. Reopen Keyboard Properties.")
    # A virtual input-method device can be marked main while the physical
    # keyboard is the one responding to the XKB group shortcut.
    def priority(pair):
        key = pair[1]
        name, main = str(key.get("name", "")).lower(), bool(key.get("main"))
        return (main and "virtual" not in name, "keyboard" in name and "virtual" not in name, main)
    groups, key = max(candidates, key=priority)
    index = key.get("active_layout_index")
    if type(index) is int and 0 <= index < len(layouts):
        return groups, index
    raise RuntimeError("Hyprland did not report a valid active keyboard layout.")


def active(settings: Settings) -> int:
    groups, index = _position(settings.layouts)
    return settings.layouts.index(groups[index])


def _select(layouts, index):
    _command("switchxkblayout", "all", str(index))
    if _position(layouts) != (layouts, index):
        raise RuntimeError("Hyprland could not switch to that keyboard layout.")


def switch(settings: Settings, index: int) -> None:
    if type(index) is not int or not 0 <= index < len(settings.layouts):
        raise ValueError("Choose an installed keyboard layout.")
    groups, old = _position(settings.layouts)
    try:
        _select(groups, groups.index(settings.layouts[index]))
    except RuntimeError:
        _select(groups, old)
        raise


def _lua(values):
    fields = ", ".join(f"{key} = {json.dumps(values[key], ensure_ascii=False)}" for key in _FIELDS)
    return "hl.config({ input = { " + fields + " } })"


def _values(settings, groups, previous):
    # The applet owns only the two shortcuts shown in its dialog. In particular
    # keep Omarchy's compose option, caps remaps and other custom XKB shortcuts.
    options = previous["kb_options"]
    if _shortcut(options) != settings.shortcut:
        tokens = [s for s in options.split(",") if s and s not in _TOGGLES]
        if settings.shortcut != "none":
            tokens.append(_toggle(settings.shortcut))
        options = ",".join(tokens)
    return dict(kb_layout=",".join(k.code for k in groups),
                kb_variant=",".join(k.variant for k in groups), kb_options=options,
                repeat_delay=settings.delay, repeat_rate=settings.rate)


def _reload(settings, values, default):
    lines = [_HEADER + json.dumps(asdict(settings)), _lua(values)]
    if len(settings.layouts) > 1:
        # Each callback runs after the keymap has been configured.
        lines.extend(['local function activate()',
                      f'  hl.exec_cmd("hyprctl switchxkblayout all {default}")',
                      'end',
                      'hl.on("hyprland.start", activate)',
                      'hl.on("config.reloaded", activate)'])
    return "\n".join(lines) + "\n"


def _save(settings, values, default):
    # Keep the data and the reload hook together in one atomic replacement.
    # Python only reads the header, never evaluates the Lua in this file.
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CONFIG.parent, delete=False)
    path = Path(stream.name)
    try:
        with stream:
            stream.write(_reload(settings, values, default))
        path.replace(CONFIG)
    finally:
        path.unlink(missing_ok=True)


def _configure(values, index):
    _command("eval", _lua(values))
    if _snapshot() != values:
        raise RuntimeError("Hyprland did not accept the keyboard settings.")
    layouts = _layouts(values["kb_layout"], values["kb_variant"])
    if _position(layouts) != (layouts, index):
        _select(layouts, index)


def apply(settings: Settings) -> None:
    """Verify the running compositor and any GTK changes before saving."""
    _validate(settings)
    groups = _groups(settings.layouts)
    default = groups.index(settings.layouts[0])
    saved = _saved()
    before = _snapshot()
    layouts = _layouts(before["kb_layout"], before["kb_variant"])
    current, index = _position(layouts)
    if current != layouts:
        raise RuntimeError("The keyboard has a custom layout order. Check its Hyprland device settings.")
    previous = saved.layouts if saved else layouts
    target = index if layouts == groups and previous == settings.layouts else default
    after = _values(settings, groups, before)
    change_input = before != after or target != index
    blink = _blink()
    change_blink = blink and settings.blink != (saved.blink if saved else (blink[1] if blink[0] else 0))
    try:
        if change_input:
            _configure(after, target)
        if change_blink:
            _set_blink(blink, (bool(settings.blink), settings.blink or blink[1]))
        _save(settings, after, default)
    except (RuntimeError, OSError) as exc:
        errors = []
        if change_input:
            try:
                _configure(before, index)
            except RuntimeError as error:
                errors.append(str(error))
        if change_blink:
            try:
                _set_blink(_blink() or (None, None), blink)
            except RuntimeError as error:
                errors.append(str(error))
        if errors:
            raise RuntimeError(f"{exc} Failed to restore: {', '.join(errors)}") from exc
        raise RuntimeError(f"Keyboard settings were not saved. {exc}") from exc
