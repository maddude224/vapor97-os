-- Vapor98 SE ships this file, so Omarchy skips its generated border template.
-- Keep these stops in sync with colors.toml and shell.toml.
local active_border_color = {
  colors = { "rgba(000080ff)", "rgba(1084d0ff)" },
  angle = 0,
}
local inactive_border_color = "rgba(808080ff)"

hl.config({
  general = {
    col = {
      active_border = active_border_color,
      inactive_border = inactive_border_color,
    },
  },
  group = {
    col = {
      border_active = active_border_color,
      border_inactive = inactive_border_color,
    },
  },
})

-- Keep window 1 in the center. New tiles always join the two side stacks.
hl.config({
  general = { layout = "master", border_size = 1, gaps_in = 3, gaps_out = 6 },
  master = {
    orientation = "center",
    mfact = 0.5625, -- 1120 | 2880 | 1120 on a G91F, before borders and gaps
    slave_count_for_center_master = 0,
    center_master_fallback = "left",
    always_keep_position = true,
    new_status = "slave",
    new_on_active = "none",
    new_on_top = false,
  },
  decoration = {
    rounding = 0, active_opacity = 1.0, inactive_opacity = 1.0,
    dim_inactive = false, dim_strength = 0,
    blur = { enabled = false }, shadow = { enabled = false },
  },
})

-- SE applets provide draggable captions and their own window controls.
-- Omarchy may load its title bars later when it configures workspace modes.
for _, class in ipairs({ "^org[.]vapor98se[.]Keyboard$", "^org[.]vapor98se[.]DellMusic$", "^org[.]vapor98se[.]Panels$",
                        "^org[.]vapor98se[.]TaskbarProperties$",
                        "^org[.]vapor98se[.]Mouse$",
                        "^org[.]vapor98se[.]System$", "^org[.]vapor98se[.]Find$",
                        "^org[.]vapor98se[.]Drives$", "^org[.]vapor98se[.]Passwords$",
                        "^org[.]vapor98se[.]Notepad$",
                        "^org[.]vapor98se[.]Network$",
                        "^org[.]vapor98se[.]NetworkSettings$",
                        "^org[.]vapor98se[.]Bluetooth$",
                        "^org[.]vapor98se[.]Monitors$",
                        "^org[.]vapor98se[.]Update$",
                        "^org[.]vapor98se[.]UpdateAuth$",
                        "^org[.]vapor98se[.]Display$", "^org[.]vapor98se[.]Explorer$" }) do
  o.window(class, {float = true, center = true})
  hl.window_rule({ match = { class = class }, opaque = true })
  if hl.plugin and hl.plugin.hyprbars then
    hl.window_rule({ match = { class = class }, ["hyprbars:no_bar"] = true })
  elseif type(o.self_framed_apps) == "string" then
    o.self_framed_apps = o.self_framed_apps .. "|" .. class
  end
end
hl.window_rule({ match = { class = "^org[.]vapor98se[.]Display$" }, border_size = 0 })
hl.window_rule({ match = { class = "^org[.]vapor98se[.]TaskbarProperties$" }, border_size = 0,
                 opacity = "1.0 override 1.0 override", no_dim = true })
hl.window_rule({ match = { class = "^org[.]vapor98se[.]Keyboard$" }, border_size = 0,
                 opacity = "1.0 override 1.0 override", no_dim = true })
-- Only the SE theme loads Keyboard Properties overrides. The first run
-- inherits Omarchy's input settings until the user actually presses Apply.
local keyboard = loadfile(os.getenv("HOME") .. "/.config/vapor98se/keyboard.lua", "t")
if keyboard then keyboard() end
local mouse = loadfile(os.getenv("HOME") .. "/.config/vapor98se/mouse.lua", "t")
if mouse then mouse() end
hl.window_rule({ match = { class = "^org[.]vapor98se[.](Explorer|DellMusic|Notepad|Network|NetworkSettings|Display|Mouse|Panels|System|Find|Drives|Passwords|Bluetooth|Monitors|Update|UpdateAuth)$" }, border_size = 0,
                 opacity = "1.0 override 1.0 override", no_dim = true })

-- The console paints its own frame but is a normal tile in the master layout.
local console = "^org[.]vapor98se[.]Terminal$"
hl.window_rule({ match = { class = console }, border_size = 0,
                 opacity = "1.0 override 1.0 override", no_dim = true })
if hl.plugin and hl.plugin.hyprbars then
  hl.window_rule({ match = { class = console }, ["hyprbars:no_bar"] = true })
elseif type(o.self_framed_apps) == "string" then
  o.self_framed_apps = o.self_framed_apps .. "|" .. console
end
-- Follow Omarchy's active terminal / file manager directory. This override
-- lives only in the SE theme and leaves explicit TUI and tmux bindings alone.
if _G.omarchy_default_bindings ~= false then
  o.rebind("SUPER + CTRL + B", "Bluetooth Devices",
    'uwsm-app -p OOMPolicy=continue -- python3 -B "$HOME/.local/share/vapor98se-kit/widgets/bluetooth.py"')
  o.rebind("SUPER + RETURN", "MS-DOS Prompt",
    'uwsm-app -p OOMPolicy=continue -- python3 -B "$HOME/.local/share/vapor98se-kit/widgets/prompt.py" --follow')
end

-- Run after the original desktop has started, without editing its startup file.
o.exec_on_start("sleep 4 && systemctl --user start vapor98se-sync.service")

-- Keep Omarchy's Super shortcuts, including Super+Space, available.
o.bind("CTRL + ESCAPE", "Windows Memphis Start menu",
       "systemctl --user kill --kill-whom=main --signal=USR1 vapor98se-taskbar.service")
