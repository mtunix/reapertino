-- The piano roll shows the region that a script selects. Used by the commands that select regions
-- (reapertino_core_region_select.lua) and by the List Editors.
--
-- After a moment without a selected region REAPER's piano roll does not follow the first one that a
-- script selects. A click it does follow, and a selection that comes with an undo step. It also
-- follows when its own region was selected before, and was not deselected by SetMediaItemSelected.
local r = reaper

-- Call it just before a script selects regions. It changes nothing that can be seen
return function()
  if r.CountSelectedMediaItems(0) > 0 then
    return
  end
  local editor = r.MIDIEditor_GetActive()
  local take = editor and r.MIDIEditor_GetTake(editor)
  if take and r.ValidatePtr2(0, take, "MediaItem_Take*") then
    r.SetMediaItemSelected(r.GetMediaItemTake_Item(take), true)
    r.SelectAllMediaItems(0, false)
  end
end
