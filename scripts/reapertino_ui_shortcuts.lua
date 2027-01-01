-- Hands keys that a panel does not want on to REAPER.
--
-- Part of the toolkit reapertino_ui.lua. A gfx window gets every key while it has the keyboard, and
-- REAPER sees none of them. So the key is translated from what gfx.getchar() returns into REAPER's
-- own shortcut (virtual key and modifiers) and sent to the main window, with a function of the SWS
-- extension. Signs like "." cannot be sent that way: for them the action with that shortcut is
-- looked up and run.
--
-- On a Mac a key with Option arrives as the character it types: Option+L is "¬", on a German keyboard
-- "@". Shortcuts.without_option() makes the key of it again.
local r = reaper
local floor = math.floor
local Shortcuts = {}
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")

-- ---------------- Keys and modifiers ----------------

-- keys as gfx.getchar() returns them: the letters of their name as a number ("left" = 1818584692)
Shortcuts.KEY = {
  left = 1818584692,
  right = 1919379572,
  up = 30064,
  down = 1685026670,
  home = 1752132965,
  ["end"] = 6647396,
  delete = 6579564,
  insert = 6909555,
  pageup = 1885828464,
  pagedown = 1885824110,
  backspace = 8,
  tab = 9,
  enter = 13,
  escape = 27,
}
local KEY = Shortcuts.KEY
local F1, F9 = 26161, 26169
local F10, F12 = 6697264, 6697266

-- the same keys as Windows (and so REAPER's shortcuts) counts them
local VIRTUAL_KEY = {
  [KEY.left] = 37,
  [KEY.up] = 38,
  [KEY.right] = 39,
  [KEY.down] = 40,
  [KEY.home] = 36,
  [KEY["end"]] = 35,
  [KEY.delete] = 46,
  [KEY.pageup] = 33,
  [KEY.pagedown] = 34,
  [KEY.insert] = 45,
}
local VIRTUAL_F1, VIRTUAL_F10 = 112, 121

-- modifiers in gfx.mouse_cap
local CTRL, SHIFT, ALT, SUPER = 4, 8, 16, 32
local ANY_MODIFIER = CTRL | SHIFT | ALT | SUPER
-- their names in the text of a shortcut, which differ on macOS and Windows
local MODIFIER_NAMES = {
  Ctrl = CTRL,
  Cmd = CTRL,
  Command = CTRL,
  ["⌘"] = CTRL,
  Shift = SHIFT,
  ["⇧"] = SHIFT,
  Alt = ALT,
  Opt = ALT,
  Option = ALT,
  ["⌥"] = ALT,
  Logo = SUPER,
  Win = SUPER,
  Super = SUPER,
  Control = SUPER,
  ["⌃"] = SUPER,
}
local UNKNOWN_MODIFIER = 64

-- Windows only: sign -> the sign on the same key without Shift. There "#" is called Shift+3 in a
-- shortcut, as on an American keyboard
local WITHOUT_SHIFT = {}
if r.GetOS():find("^Win") then
  local shifted, plain = '!@#$%^&*()_+{}|:"<>?~', "1234567890-=[]\\;',./`"
  for i = 1, #shifted do
    WITHOUT_SHIFT[shifted:sub(i, i)] = plain:sub(i, i)
  end
end

-- ---------------- Helpers ----------------

-- "Ctrl+Shift+K" -> modifiers (a number like gfx.mouse_cap), "K"
function Shortcuts.parse(text)
  local modifiers = 0
  while true do
    local name, rest = text:match("^([^+]+)%+(.+)$")
    if not name then
      return modifiers, text
    end
    modifiers = modifiers | (MODIFIER_NAMES[name] or UNKNOWN_MODIFIER)
    text = rest
  end
end

-- Ctrl or Super with a letter arrives as 1 to 26. But 8, 9 and 13 are Backspace, Tab and Enter as well
local function is_control_letter(key)
  return key <= 26 and key ~= KEY.backspace and key ~= KEY.tab and key ~= KEY.enter
end

-- the capital letter (65 to 90) of a key pressed with a modifier, or of a small letter. Else nil
local function letter_of(key)
  if key >= 257 and key <= 282 then -- Ctrl+Alt
    return key - 192
  elseif key >= 321 and key <= 346 then -- Alt
    return key - 256
  elseif key <= 26 then -- Ctrl or Super
    return key + 64
  elseif key >= 97 and key <= 122 then -- small letter
    return key - 32
  end
end

-- ---------------- Option on a Mac ----------------

local IS_MAC = (os.getenv("REAPERTINO_OS") or r.GetOS()):lower():find("^%a*os") ~= nil
local LAYOUT_COUNTS = 5 -- seconds until macOS is asked again which keyboard layout is chosen
local layout, layout_at
local layouts -- {name of the layout = four tables {character that arrives = character of the key}}

-- "com.apple.keylayout.SwissGerman" or "Swiss German" -> "swissgerman"
local function layout_name(text)
  local name = text:match("keylayout%.(.+)") or text
  return (name:lower():gsub("[^a-z0-9]", ""))
end

-- what "defaults read com.apple.HIToolbox" says about the layout -> its name, or nil
function Shortcuts.layout_in(settings)
  local id = settings:match('AppleCurrentKeyboardLayoutInputSourceID%s*=%s*"?([^";\n]+)')
  local selected = settings:match("AppleSelectedInputSources%s*=%s*(%b())") or ""
  local name = id or selected:match('"KeyboardLayout Name"%s*=%s*"?([^";\n]+)')
  return name and layout_name(name)
end

local function current_layout()
  local now = r.time_precise()
  if not layout or now - layout_at > LAYOUT_COUNTS then
    local settings = r.ExecProcess("/usr/bin/defaults read com.apple.HIToolbox", 1000)
    layout, layout_at = Shortcuts.layout_in(settings or "") or "us", now
  end
  return layout
end

local function keys_of_layout(name)
  if not layouts then
    layouts = dofile(HERE .. "reapertino_ui_mac_keys.lua")
  end
  local tables = layouts[name] or layouts.us -- "ABC" has the keys of "U.S."
  for i, pairs_of_characters in ipairs(tables) do
    if type(pairs_of_characters) == "string" then
      local keys, arrives = {}, nil
      for _, code in utf8.codes(pairs_of_characters) do
        if arrives then
          keys[arrives], arrives = code, nil
        else
          arrives = code
        end
      end
      tables[i] = keys
    end
  end
  return tables
end

-- A key with Option as it arrives on a Mac -> as it arrives on other systems: a letter as one with
-- Alt, a sign as the sign on the key. Everything else stays as it is. Not for a key that is typed into
-- a text. modifiers: like gfx.mouse_cap. name: of the layout, for the tests
function Shortcuts.without_option(key, modifiers, name)
  local code = key >> 24 == string.byte("u") and key & 0xFFFFFF or key
  local is_character = code > 32 and code < 256 or code ~= key
  if modifiers & ALT == 0 or not is_character then
    return key
  end
  local tables = keys_of_layout(name or current_layout())
  local shift = modifiers & SHIFT ~= 0 and 1 or 0
  local with_command = modifiers & CTRL ~= 0 and tables[3 + shift][code]
  local plain = with_command or tables[1 + shift][code]
  if not plain then
    return key
  elseif plain < 97 or plain > 122 then
    return plain
  end
  return modifiers & CTRL ~= 0 and plain + 160 or plain + 224 -- see letter_of
end

-- the key that gfx.getchar() gave, for everything but a text. mouse: U.mouse
function Shortcuts.key_of(key, mouse)
  if not IS_MAC then
    return key
  end
  return Shortcuts.without_option(key, floor(gfx.mouse_cap) | (mouse.cap or 0))
end

-- ---------------- Which key is it? ----------------

-- Super with a letter? These commands (hide, arm, mute tracks) belong to REAPER. Super+H looks like
-- Backspace, Super+X like Ctrl+X. mouse: U.mouse
function Shortcuts.is_super_letter(key, mouse)
  local modifiers = floor(gfx.mouse_cap)
  if modifiers & (CTRL | SUPER) == 0 and is_control_letter(key) then
    modifiers = mouse.cap or 0
  end
  return key >= 1 and key <= 26 and modifiers & (CTRL | SUPER) == SUPER
end

-- Ctrl or Super with H, I or M: they arrive as Backspace, Tab and Enter
function Shortcuts.is_ambiguous_letter(key)
  local special = key == KEY.backspace or key == KEY.tab or key == KEY.enter
  return special and floor(gfx.mouse_cap) & (CTRL | SUPER) ~= 0
end

-- is this key the shortcut of a command of ReaPertino? command: "NEW_TRACKS". Only shortcuts with
-- Ctrl, Alt or Super and a letter are looked at
function Shortcuts.opens(key, command)
  local modifiers = floor(gfx.mouse_cap)
  local id = r.NamedCommandLookup("_RSREAPERTINO_" .. command)
  if id == 0 or key < 1 or key > 346 then
    return false
  end
  local letter = letter_of(key) or key
  if letter < 65 or letter > 90 or modifiers & (CTRL | ALT | SUPER) == 0 then
    return false
  end
  for i = 0, r.CountActionShortcuts(0, id) - 1 do
    local _, text = r.GetActionShortcutDesc(0, id, i)
    local wanted_modifiers, wanted_key = Shortcuts.parse(text)
    if wanted_key == string.char(letter) and wanted_modifiers == modifiers & ANY_MODIFIER then
      return true
    end
  end
  return false
end

-- ---------------- Sending ----------------

-- Signs have no virtual key here: the number of "." is that of Delete, "-" is Insert, "'" an arrow.
-- So the action that has this sign as its shortcut is looked up and run. true when there is one
local function run_action_of_sign(key, modifiers)
  local sign = string.char(key)
  local unshifted = WITHOUT_SHIFT[sign]
  local wanted = modifiers & (CTRL | ALT | SUPER)
  local plain_star = sign == "*" and modifiers & ANY_MODIFIER == 0
  local numpad_star -- the action on "NumPad *", when no other has the sign
  local i = 0
  while true do
    local id = r.kbd_enumerateActions(0, i)
    if not id or id == 0 then
      break
    end
    i = i + 1
    for n = 0, r.CountActionShortcuts(0, id) - 1 do
      local _, text = r.GetActionShortcutDesc(0, id, n)
      local last = text:sub(-1)
      if last == sign or last == unshifted then
        local has_modifiers, has_key = Shortcuts.parse(text)
        local same = has_key == sign and has_modifiers == wanted
        local same_unshifted = unshifted
          and has_key == unshifted
          and has_modifiers == wanted | SHIFT
        if same or same_unshifted then
          r.Main_OnCommand(id, 0)
          return true
        end
      end
      if plain_star and text == "NumPad *" then
        numpad_star = id
      end
    end
  end
  if numpad_star then
    r.Main_OnCommand(numpad_star, 0)
  end
  return numpad_star ~= nil
end

-- gives a key to REAPER as if it had been pressed in the main window. false when REAPER has nothing
-- on it, or without SWS. mouse: U.mouse
function Shortcuts.send(key, mouse)
  if not r.CF_SendActionShortcut then
    return false
  end
  local modifiers = floor(gfx.mouse_cap)
  -- A busy machine reads the key when Ctrl or Super are up again: then what was down a moment ago
  -- counts, else Ctrl
  if is_control_letter(key) and modifiers & (CTRL | SUPER) == 0 then
    local before = (mouse.cap or 0) & (CTRL | SUPER)
    modifiers = modifiers | (before ~= 0 and before or CTRL) | (mouse.shift and SHIFT or 0)
  end
  if key > 32 and key < 127 and not string.char(key):match("%w") then
    return run_action_of_sign(key, modifiers)
  end

  local with_ctrl_or_super = modifiers & (CTRL | SUPER)
  local virtual = VIRTUAL_KEY[key]
  if virtual then -- found in the table
  elseif key >= F1 and key <= F9 then
    virtual = key - F1 + VIRTUAL_F1
  elseif key >= F10 and key <= F12 then
    virtual = key - F10 + VIRTUAL_F10
  -- Ctrl+Backspace deletes tracks, and Super+H hides them: both arrive as 8. With I and M (9 and 13)
  -- only the letters have a command, not Tab and Enter
  elseif key == KEY.backspace and with_ctrl_or_super ~= SUPER then
    virtual = KEY.backspace
  elseif key <= 26 and with_ctrl_or_super == 0 then
    virtual = key
  else
    virtual = letter_of(key) or key
  end
  return virtual < 256
    and r.CF_SendActionShortcut(r.GetMainHwnd(), 0, virtual, modifiers & ANY_MODIFIER)
end

return Shortcuts
