# Draw every picture with our own code

The first plan was to take the pictures we do not change from REAPER's Default 7 theme, but we found no licence for them. So each picture
of the theme, the panels and the track icons is drawn by Python code in this repository, and nothing comes from Apple, from REAPER's
theme or from other themes. Sizes and colours were measured in the pictures of Apple's public guide; measuring is fine, copying is not.
So nothing in the project stands in the way of publishing it under the GPL.

## Consequences

- To change a picture, change its code. A PNG file edited by hand is lost with the next build.
- `tests/test_theme.py` compares the built themes with Default 7: nothing may be a copy, and nothing REAPER asks for may be missing.
