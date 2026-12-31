-- What all parts of the Flex Pitch view share: what is shown now, and what the mouse and the keys are
-- doing with it. A part of reapertino_panel_pitch.lua, which lists the other parts.
local r = reaper

-- U: reapertino_ui.lua, shared: what Flex Time hands over, see reapertino_flex_panel_modes.lua
return function(U, shared)
  local E = dofile(shared.here .. "reapertino_pitch_engine.lua")
  local panel = {
    ui = U,
    shared = shared,
    see = shared.see,
    engine = E,
    ear = shared.voice(),
    region = dofile(shared.here .. "reapertino_pitch_region.lua")(E, shared.flex),
  }

  -- ---------------- What is shown ----------------
  -- One entry for each selected region:
  --   item, guid
  --   is_due       it must be read again
  --   doc          as R.read gives it (reapertino_pitch_region.lua), nil: it cannot be read
  --   sound        R.who: which sound it is
  --   name, colour, ink   of the region; ink is the colour for drawing with it
  --   job          of the ear (E.job of reapertino_pitch_ear.lua)
  --   is_ready     the ear has heard all of it. Only then it has
  --     track      the curve of the ear, as the region is heard
  --     notes      see reapertino_pitch_notes.lua
  --     curve      the correction (E.curve)
  --     tune, key  what the whole line tells (E.listen)
  --     peak       loudness of the loudest frame in a note, dB
  --   no           a sentence: why its notes cannot be shown
  --   is_refused   because several notes seem to sound at once
  --   amount, calm what the sliders Correct and Steady stood at, for the button Correct
  panel.entries = {}
  panel.shown = 1 -- the number of the one that is shown
  panel.current = nil -- the shown entry when it can be worked with
  panel.why = "Select a recording of one voice or one instrument to see its notes." -- or else
  panel.selection = "" -- the GUIDs of all selected regions
  panel.signature = "" -- R.sign when they were read, nil: read them again
  panel.serial = 0 -- goes up with each change of what is shown

  -- how many entries the ear has not heard yet, and how far it is
  panel.waiting, panel.percent = 0, 0

  -- ---------------- What the user is doing ----------------
  panel.selected = {} -- [note] = true
  panel.last = nil -- the note the arrow keys start from

  -- A change that is not written yet, or nil. Everything shows what will come:
  --   name        of the undo step
  --   set, notes  as they were
  --   picked      [number of a selected note] = true, last: the number of panel.last
  --   is_wide     it is for all entries
  --   fn          what is done, see changes.preview
  --   is_changed  fn has changed something
  --   is_update   writes the entries anew that somebody else has changed
  --   nudged, by, time   for the arrow keys: by how much, and when the last key came
  --   is_fine     they move by cents, not by steps of the scale
  panel.work = nil

  -- What the mouse drags, or nil: {kind = ...}
  --   "slider"    id, x = the mouse, place = where the knob is, with fractions
  --   "band"      x, y, x2, y2, before = what was selected
  --   "toggle"    note: Shift-click selects it or takes it away
  --   "move" or one of HANDLES in reapertino_pitch_panel_handles.lua
  --               number of the note, round, y = the mouse, distance in pixels
  panel.drag = nil

  -- A command that came while the ear was busy: {id, name, fn}. It is done as soon as all is heard
  panel.pending = nil

  -- ---------------- The view ----------------
  panel.view = {
    start = 0, -- project time at the left edge of the picture
    scale = 100, -- pixels in a second
    shows_all = true, -- all of the region is shown, also when the window gets another size
    top = 72, -- the pitch at the upper edge of the lanes, with a fraction
    row = 14, -- height of a semitone in pixels
    own_row = nil, -- the same when the user has chosen it
    is_scrolled = nil, -- the user has scrolled up or down
    low = nil, -- the lowest and the highest note,
    high = nil,
    range_of = nil, -- of this sound
    height = nil, -- of the lanes in the last pass
  }
  -- the sizes of this pass, see layout in reapertino_panel_pitch.lua
  panel.size = {}

  -- ---------------- Small helpers ----------------
  function panel.round(v)
    return math.floor(v + 0.5)
  end

  function panel.plural(count, one, many)
    return count == 1 and one or many
  end

  function panel.copy(values)
    local new = {}
    for k, v in pairs(values) do
      new[k] = v
    end
    return new
  end

  -- a colour between two. part: 0 = the first one, 1 = the second one
  function panel.mix(a, b, part)
    return {
      a[1] + (b[1] - a[1]) * part,
      a[2] + (b[2] - a[2]) * part,
      a[3] + (b[3] - a[3]) * part,
    }
  end

  function panel.is_playing()
    local PLAYING = 1
    return r.GetPlayState() & PLAYING == PLAYING
  end

  -- the time of the playhead, or of the edit cursor
  function panel.playhead()
    return panel.is_playing() and r.GetPlayPosition2() or r.GetCursorPosition()
  end

  -- can its notes be changed?
  function panel.is_ready()
    return panel.current ~= nil and panel.current.is_ready
  end

  return panel
end
