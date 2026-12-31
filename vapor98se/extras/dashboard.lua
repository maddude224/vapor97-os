-- The late filename lets LazyVim merge the existing Snacks actions first.
local marker = vim.fn.expand("~/.local/state/omarchy/current/theme.name")
local ok, state = pcall(vim.fn.readfile, marker, "", 1)
if not ok or state[1] ~= "vapor98se" then
  return {}
end

local function header()
  local items = {}
  local function line(text)
    table.insert(items, { text = text, align = "center" })
  end
  local function ink(name, fg, bg)
    local group = "Vapor98SE" .. name
    vim.api.nvim_set_hl(0, group, { fg = fg, bg = bg, bold = bg ~= nil })
    return group
  end

  local wide = vim.o.columns >= 61
  local dark = vim.o.background == "dark"
  local sky = dark and {
    "#FFFFFF", "#D8F3FF", "#A4E4FF", "#70CEFF",
    "#4CBBFF", "#28ABF3", "#1C98E0", "#1084D0",
  } or {
    "#000080", "#003896", "#0059AA", "#026DB2",
    "#007597", "#0A629F", "#074E98", "#003875",
  }
  if vim.o.lines >= 19 and vim.o.columns >= 31 then
    local title = " ▣  Neovim"
    -- A horizontal #000080 to #1084D0 caption, one color per text cell.
    local cells = wide and 50 or 20
    local strip = { { title, hl = ink("Title", "#FFFFFF", "#000080") } }
    local steps = cells - vim.fn.strdisplaywidth(title)
    for i = 1, steps do
      local t = i / steps
      local bg = string.format("#%02X%02X%02X", math.floor(16 * t), math.floor(132 * t), 128 + math.floor(80 * t))
      table.insert(strip, { " ", hl = ink("Caption" .. i, "#FFFFFF", bg) })
    end
    table.insert(strip, { " _ □ × ", hl = ink("Controls", "#000000", "#C0C0C0") })
    line(strip)
  end
  if wide and vim.o.lines >= 32 then
    local path = vim.fn.expand("~/.local/share/vapor98se-extras/horizon.txt")
    local read, art = pcall(vim.fn.readfile, path, "", #sky)
    if read then
      for i, row in ipairs(art) do
        local pad = math.max(0, 57 - vim.fn.strdisplaywidth(row))
        line({ { row .. string.rep(" ", pad), hl = ink("Sky" .. i, sky[i]) } })
      end
    end
  elseif vim.o.lines >= 20 and vim.o.columns >= 22 then
    line({
      { "V A P O R  ", hl = ink("Name", sky[1]) },
      { "9 8  S E", hl = ink("Year", sky[3]) },
    })
  end
  if vim.o.lines >= 21 and vim.o.columns >= 24 then
    local dots = {}
    local palette = dark and { "#1084D0", "#2A95DF", "#51ADF0", "#73C5FF", "#9BDAFF", "#C9ECFF", "#FFFFFF" }
      or { "#000080", "#022A93", "#0445A4", "#0660B5", "#0870C3", "#1084D0", "#2C93D8" }
    for i, color in ipairs(palette) do
      table.insert(dots, { i == 1 and "●" or "  ●", hl = ink("Dot" .. i, color) })
    end
    line(dots)
  end
  if #items > 0 then
    items[#items].padding = 1
  end
  return items
end

return {
  "folke/snacks.nvim",
  opts = function(_, opts)
    opts.dashboard = opts.dashboard or {}
    opts.dashboard.width = math.min(57, math.max(20, vim.o.columns - 4))
    opts.dashboard.sections = {
      header,
      { section = "keys", gap = vim.o.lines >= 36 and 1 or 0, padding = 1 },
      { section = "startup" },
    }
  end,
}
