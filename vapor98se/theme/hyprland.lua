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
for _, class in ipairs({ "^org[.]vapor98se[.]DellMusic$", "^org[.]vapor98se[.]Panels$", "^org[.]vapor98se[.]Display$" }) do
  o.window(class, {float = true, center = true})
  hl.window_rule({ match = { class = class }, opaque = true })
  if hl.plugin and hl.plugin.hyprbars then
    hl.window_rule({ match = { class = class }, ["hyprbars:no_bar"] = true })
  elseif type(o.self_framed_apps) == "string" then
    o.self_framed_apps = o.self_framed_apps .. "|" .. class
  end
end
hl.window_rule({ match = { class = "^org[.]vapor98se[.]Display$" }, border_size = 0 })

-- Run after the original desktop has started, without editing its startup file.
o.exec_on_start("sleep 4 && systemctl --user start vapor98se-sync.service")

-- Keep Omarchy's Super shortcuts, including Super+Space, available.
o.bind("CTRL + ESCAPE", "Windows Memphis Start menu",
       "systemctl --user kill --kill-whom=main --signal=USR1 vapor98se-taskbar.service")
