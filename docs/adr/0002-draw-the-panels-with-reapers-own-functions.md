# Draw the panels with REAPER's own functions

All panels are drawn with `gfx`, which is part of REAPER, through a toolkit of our own (`scripts/reapertino_ui.lua`). An extension for
user interfaces would bring finished controls, but everybody would have to install it first. The price is that mouse, keys, focus, menus
and sharp letters on every screen are our work.

## Consequences

- The SWS extension may add something, for example listening to loops. Without it a panel still opens and says what is missing.
