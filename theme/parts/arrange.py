"""Arrange view, ruler, regions, piano roll, lists and windows. Most of it is drawn by REAPER itself, with the colours and fonts of the
.ReaperTheme file: this part writes them, one function for each area. At the end are the few pictures: regions and their buttons, the
colours of the notes, fixed lanes and scrollbars.

The colours that are noticeable come from the palettes. What is written here as a number was chosen to fit them, or measured in Logic.
In REAPER, *Theme development: Show theme tweak/configuration window* shows what each key is for.

Keys that Logic has nothing for are in rest.py. mcp.py, transport.py and toolbar.py write those of their own area."""

import kit
from kit import (
    BLACK,
    CLEAR,
    PINK,
    WHITE,
    Pen,
    darken,
    draw_mode,
    hsv,
    lighten,
    mix,
    shade,
)
from parts import icons
from PIL import Image

# Pixels of the fonts 1 to 16 in theme/rtconfig, REAPER has no more. Each scale needs five that stand one after the other: 9, 10, 11, 12
# and 14 at 100 %. Those for 125 % share three with them and one with 200 %
FONTS = (
    *(9, 10),
    *(11, 12, 14),  # 100 % ends here, 125 % begins
    *(15, 18),  # 125 % ends here, 200 % begins with 18
    *(20, 22, 24, 28),
    *(14, 15, 16, 18, 21),  # 150 %
)

PLAYHEAD = (188, 188, 188)  # Logic's playhead while it stands still
REGION_GREY = (110, 116, 122)  # a region on a track without a colour
# A selected region: all of it on a track without a colour, three quarters of its title band on the others. Not white, the waveform is white
SELECTED = (176, 180, 184)
SELECTED_ALONE = (128, 134, 140)  # darker, see regions()


def build(c):
    # colours and fonts
    fonts(c)
    main_window(c)
    track_list(c)
    lanes_and_grid(c)
    cursors_and_selections(c)
    ruler(c)
    regions(c)
    fades_and_faders(c)
    items_in_detail(c)
    muted_and_locked(c)
    envelopes(c)
    meters(c)
    piano_roll(c)
    lists(c)
    score(c)
    media_explorer(c)
    docker(c)
    old_windows(c)
    wiring(c)
    # pictures
    region_background(c)  # item_bg, item_bg_sel
    region_buttons(c)  # item_mute_*, item_lock_*, item_fx_*, ...
    c.empty("item_seldot.png", 4, 4)  # a selected region has a light title band and outline instead
    edit_cursor_on_track(c)  # cursor_seltrack
    note_colours(c)  # midi_note_colormap
    lane_size_buttons(c)  # fixed_lanes_*
    lane_play_buttons(c)  # lane_solo_*
    scrollbars(c)  # scrollbar*


def is_dark13(c):
    return c.variant == "dark13"


# ---------------- Fonts ----------------


def fonts(c):
    for i, px in enumerate(FONTS):
        c.font(f"user_font{i}", px)
    c.font("lb_font", 11)
    c.font("lb_font2", 12)
    c.font("tl_font", 11)
    c.font("mi_font", 11)


# ---------------- Window and track list ----------------


def main_window(c):
    """the parts around the arrange view"""
    p = c.p
    c.color("col_main_bg2", p["header"] if is_dark13(c) else p["panel"])
    c.color("col_main_text2", p["text"])
    c.color("col_main_textshadow", p["panel"])
    c.color("col_main_3dhl", p["panel"])
    c.color("col_main_3dsh", p["header_line"])
    c.color("col_main_resize2", p["accent"])


def track_list(c):
    p = c.p
    c.color("col_tracklistbg", p["header"] if is_dark13(c) else p["panel"])
    c.color("col_tcp_text", p["text"])
    c.color("col_tcp_textsel", WHITE)
    c.color("col_seltrack", p["header_sel"])
    c.color("col_seltrack2", p["header"])
    c.color("tcplocked_color", BLACK)
    c.raw("tcplocked_drawmode", draw_mode(0.35))
    c.color("pinned_track_gap", p["header_line"])
    c.color("tcp_pinned_track_gap", p["header_line"])
    c.raw("tcp_pinned_track_gap_mode", draw_mode(1))


# ---------------- Arrange view ----------------


def lanes_and_grid(c):
    p = c.p
    background = p["arrange"]
    c.color("col_arrangebg", background)
    c.color("arrange_vgrid", background)
    c.color("col_tr1_bg", background)
    c.color("col_tr2_bg", background)
    c.color("selcol_tr1_bg", p["arrange_alt"])
    c.color("selcol_tr2_bg", p["arrange_alt"])
    # Logic 13 has lighter lines between the tracks, 11 and 12 darker ones
    line = lighten(background, 0.045) if is_dark13(c) else darken(background, 0.13)
    c.color("col_tr1_divline", line)
    c.color("col_tr2_divline", line)
    c.color("col_envlane1_divline", line)
    c.color("col_envlane2_divline", line)

    # Logic's grid is lighter than the background, also where it crosses the regions. Bars, beats, between beats
    c.color("col_gridlines2", WHITE)
    c.raw("col_gridlines2dm", draw_mode(0.13))
    c.color("col_gridlines3", WHITE)
    c.raw("col_gridlines3dm", draw_mode(0.06))
    c.color("col_gridlines", WHITE)
    c.raw("col_gridlines1dm", draw_mode(0.05))
    c.color("guideline_color", WHITE)
    c.raw("guideline_drawmode", draw_mode(0.5))

    # fixed lanes
    c.color("track_lane_tabcol", p["button"])
    c.color("track_lanesolo_tabcol", p["solo"])
    c.color("track_lanesolo_text", (170, 170, 170))
    c.color("track_lane_gutter", BLACK)
    c.raw("track_lane_gutter_drawmode", draw_mode(0.15))


def cursors_and_selections(c):
    p = c.p
    # The playhead that runs is white and two pixels wide. While it stands REAPER blinks between two colours, so both are the same
    c.color("col_cursor", PLAYHEAD)
    c.color("col_cursor2", PLAYHEAD)
    c.color("playcursor_color", WHITE)
    c.raw("playcursor_drawmode", draw_mode(1))
    c.color("mouseitem_color", WHITE)
    c.raw("mouseitem_mode", draw_mode(0.25))
    # Time selection. This is also the outline of the playhead's handle; menus/reapertino_control_bar_state.lua turns it grey while
    # Cycle is off
    c.color("col_tl_bgsel", WHITE)
    c.raw("timesel_drawmode", draw_mode(0.03))
    c.color("col_tl_bgsel2", p["cycle_bar"])
    # selecting with the mouse
    c.color("marquee_fill", WHITE)
    c.raw("marquee_drawmode", draw_mode(0.15))
    c.color("marquee_outline", (210, 210, 210))
    c.color("marqueezoom_fill", p["accent"])
    c.raw("marqueezoom_drawmode", draw_mode(0.2))
    c.color("marqueezoom_outline", p["accent"])
    # razor edits
    c.color("areasel_fill", WHITE)
    c.raw("areasel_drawmode", draw_mode(0.17))
    c.color("areasel_outline", WHITE)
    c.raw("areasel_outlinemode", draw_mode(0.5))
    # comping
    c.color("linkedlane_fill", p["accent"])
    c.raw("linkedlane_fillmode", draw_mode(0.14))
    c.color("linkedlane_outline", p["accent"])
    c.raw("linkedlane_outlinemode", draw_mode(0.9))


def ruler_colour(c):
    return c.p["ruler"] if is_dark13(c) else lighten(c.p["ruler"], 0.08)


def ruler(c):
    """with the lanes of regions, markers and tempo. They look like Logic's global tracks: grey lanes, dark lines between them"""
    p = c.p
    background = ruler_colour(c)
    c.color("col_tl_bg", background)
    # one colour for bar numbers, bar lines, beat ticks and the outline of the cycle strip, the second is for numbered beats
    c.color("col_tl_fg", (172, 172, 172))
    c.color("col_tl_fg2", (120, 120, 120))

    lane, gap = ((48, 48, 48), (13, 13, 13)) if is_dark13(c) else ((69, 69, 69), (46, 46, 46))
    c.color("region_lane_bg", lane)
    c.color("marker_lane_bg", gap)
    c.color("ts_lane_bg", background if is_dark13(c) else darken(background, 0.18))
    c.color("ruler_header_text", p["text_dim"])
    c.color("region", (78, 84, 92))
    c.color("region_lane_text", p["text"])
    c.color("region_edge", gap)
    c.color("region_edge_sel", WHITE)
    c.color("marker", (116, 116, 116))
    c.color("marker_lane_text", p["text"])
    c.color("marker_edge", lane)
    c.color("marker_edge_sel", WHITE)
    c.color("col_tsigmark", (120, 130, 140))
    c.color("ts_lane_text", p["text_dim"])
    c.color("timesig_sel_bg", p["accent"])


def regions(c):
    """Logic's regions are REAPER's media items, and `region` means them in this file, except for the lane of regions in the ruler"""
    c.color("col_mi_bg", REGION_GREY)
    c.color("col_mi_bg2", REGION_GREY)
    # A selected region on a track without a colour, and the field behind the title of every selected region. There it is mixed with a
    # quarter of the track colour (selitem_tintalpha in the settings of install.py), exactly like the band of item_bg_sel.png
    for key in ("col_tr1_itembgsel", "col_tr2_itembgsel"):
        c.color(key, SELECTED)
        # The theme alone has no title band: a dark name could not be read on dark tracks, and a white one not on SELECTED
        c.alone_colors[key] = kit.native(SELECTED_ALONE)
    c.alone_colors["col_mi_label_sel"] = kit.native(WHITE)
    c.raw("itembg_drawmode", draw_mode(1))
    c.color("col_mi_label", WHITE)
    c.color("col_mi_label_sel", (30, 32, 36))
    c.color("col_mi_label_float", (215, 215, 215))
    c.color("col_mi_label_float_sel", WHITE)
    # waveforms and notes: REAPER mixes in a quarter of the track colour, that is Logic's pale tint
    for key in ("col_tr1_peaks", "col_tr2_peaks", "col_tr1_ps2", "col_tr2_ps2"):
        c.color(key, WHITE)
    for key in ("col_peaksedge", "col_peaksedge2", "col_peaksedgesel", "col_peaksedgesel2"):
        c.color(key, WHITE)
    c.color("col_peaksfade", lighten(REGION_GREY, 0.4))
    c.color("col_peaksfade2", lighten(REGION_GREY, 0.4))


def fades_and_faders(c):
    c.color("col_mi_fades", WHITE)
    # Fader groove of a track with armed automation, half mixed over the groove of mcp.py: 1 while REAPER writes, 2 in Read, 3 in Touch,
    # Latch and Write when nothing is written. Track and automation lane sliders have a transparent groove and do not show it
    groove = (10, 10, 10) if is_dark13(c) else (57, 57, 57)
    c.color("col_fadearm", (190, 40, 36))
    c.color("col_fadearm2", groove)
    c.color("col_fadearm3", groove)
    c.color("fadezone_color", WHITE)
    c.raw("fadezone_drawmode", draw_mode(0.20))
    c.color("fadearea_color", WHITE)
    c.raw("fadearea_drawmode", draw_mode(0))
    c.color("col_mi_fade2", WHITE)
    c.raw("col_mi_fade2_drawmode", draw_mode(0))


def items_in_detail(c):
    """edges, groups, takes, stretch markers"""
    p = c.p
    # The gap between two regions, one pixel at every scale. Not in the picture of a region: REAPER draws notes and waveforms over that, but
    # under this line
    for key in ("col_mi_left", "col_mi_leftsel"):
        c.color(key, p["arrange"])
        c.raw(key + "b", draw_mode(1))
    c.color("item_grouphl", WHITE)
    c.color("col_offlinetext", (60, 60, 60))
    c.color("selitem_tag", WHITE)
    c.color("selitem_dot", WHITE)
    c.color("activetake_tag", p["accent"])
    # Stretch markers, also those of the Flex panel: quiet, a quantized region has one at each hit. The handles stay to be dragged, the
    # numbers are dark so that they do not mix with the waveform
    c.color("col_stretchmarker", WHITE)
    for ending in ("h0", "h1", "h2", "b"):
        c.color("col_stretchmarker_" + ending, (200, 204, 210))
    c.raw("col_stretchmarkerm", draw_mode(0.3))
    c.color("col_stretchmarker_text", (60, 64, 70))
    c.color("col_stretchmarker_tm", p["cycle"])
    c.color("take_marker", p["cycle"])
    c.color("take_marker_sel", p["accent"])


def muted_and_locked(c):
    # Muted tracks: one overlay for the lane and its regions. The colour of the lane half over it keeps the lane as it is, and the
    # regions get dark in their own colour. Grey ones as in Logic (blend mode 5: hue, saturation, value) come only with a black lane,
    # and dark track colours vanish in it
    c.color("mute_overlay_col", c.p["arrange"])
    c.raw("mute_overlay_mode", draw_mode(0.55))
    # Logic shows unused takes and inactive track alternatives in grey. A grey over them, not blend mode 5: that makes every
    # colour darker by the same amount, so regions of dark tracks, and of those without a colour, were black
    c.color("inactive_take_overlay_col", (104, 104, 104))
    c.raw("inactive_take_overlay_mode", draw_mode(0.75))
    c.color("locked_overlay_col", BLACK)
    c.raw("locked_overlay_mode", draw_mode(0.12))
    c.color("auto_item_unsel", (120, 120, 120))


def envelopes(c):
    """volume yellow, pan green, mute blue as on Logic's lanes"""
    p = c.p
    for key in ("col_env1", "col_env2", "env_trim_vol", "env_item_vol", "col_env7", "col_env9"):
        c.color(key, p["envelope_volume_line"])
    for key in ("col_env3", "col_env4", "env_item_pan", "col_env8", "col_env10"):
        c.color(key, p["envelope_pan_line"])
    for key in ("env_track_mute", "env_sends_mute", "env_item_mute"):
        c.color(key, p["mute"])
    light_blue = (120, 200, 230)
    c.color("col_env5", (210, 140, 230))
    c.color("col_env6", light_blue)
    c.color("env_item_pitch", light_blue)
    c.color("col_env11", light_blue)
    c.color("col_env12", (235, 150, 60))
    c.color("col_env13", (90, 175, 235))
    c.color("col_env14", (235, 120, 150))
    c.color("col_env15", (165, 140, 240))
    c.color("col_env16", (90, 210, 190))


def meters(c):
    """meters without pictures of their own. mcp.py writes col_vubot and col_vumidi again, for the mixer"""
    p = c.p
    green, yellow = (78, 200, 92), (232, 200, 50)
    c.color("col_vuclip", p["rec"])
    c.color("col_vutop", (226, 60, 44))
    c.color("col_vumid", yellow)
    c.color("col_vubot", green)
    c.raw("col_vudoint", 0)
    c.color("col_vuintcol", darken(p["well"], 0.16) if is_dark13(c) else (47, 47, 48))
    c.color("col_vumidi", mix(green, p["strip"], 0.6))
    c.color("col_vuind1", p["well"])
    c.color("col_vuind2", (40, 90, 46))
    c.color("col_vuind3", green)
    c.color("col_vuind4", yellow)
    c.color("vu_gr_bgcol", p["well"])
    c.color("vu_gr_fgcol", (235, 170, 60))


# ---------------- Piano roll ----------------


def piano_roll(c):
    # Rows of the white and the black keys, the line under every C, measured in Logic 13 and 11
    if is_dark13(c):
        white_row, black_row, octave_line = (35, 35, 35), (14, 14, 14), (51, 51, 51)
    else:
        white_row, black_row, octave_line = (45, 45, 45), (35, 35, 35), (69, 69, 69)

    # the area under the notes takes the colour of the ruler
    c.color("midi_rulerbg", (29, 29, 29) if is_dark13(c) else ruler_colour(c))
    c.color("midi_rulerfg", (214, 214, 214))
    c.color("midi_trackbg1", white_row)
    c.color("midi_trackbg2", black_row)
    c.color("midi_trackbg_outer1", darken(white_row, 0.35))
    c.color("midi_trackbg_outer2", darken(black_row, 0.35))
    c.color("midi_inline_trackbg1", white_row)
    c.color("midi_inline_trackbg2", black_row)
    # bar, beat, division
    c.color("midi_grid2", WHITE)
    c.raw("midi_griddm2", draw_mode(0.10))
    c.color("midi_grid3", WHITE)
    c.raw("midi_griddm3", draw_mode(0.07))
    c.color("midi_grid1", WHITE)
    c.raw("midi_griddm1", draw_mode(0.055))
    c.color("midi_gridhc", WHITE)
    c.raw("midi_gridhcdm", draw_mode(0.05))
    c.color("midi_gridh", BLACK)
    c.raw("midi_gridhdm", draw_mode(0.10))
    c.color("midioct", octave_line)
    c.color("midioct_inline", octave_line)
    # row of the last touched note: Logic marks none, so barely visible
    c.color("midi_selpitch1", lighten(white_row, 0.035))
    c.color("midi_selpitch2", lighten(black_row, 0.035))
    # Logic shows the cycle in the ruler only
    c.color("midi_selbg", WHITE)
    c.raw("midi_selbg_drawmode", draw_mode(0.03))
    c.color("midi_leftbg", c.p["panel"])

    # Keys. REAPER draws the white ones a quarter darker when their red is above 192. 3: the key under the mouse, and the lines between
    # white keys
    c.color("midi_noteon_flash", (102, 151, 207))
    c.color("midi_pkey1", (192, 195, 197))
    c.color("midi_pkey2", (35, 35, 35))
    c.color("midi_pkey3", (102, 112, 128))
    c.color("midi_ccbut", c.p["button"])
    c.color("midi_ccbut_text", c.p["text"])
    c.color("midi_ccbut_arrow", c.p["text"])
    c.color("midi_endpt", (130, 130, 130))

    piano_roll_note_colours(c, white_row)


def piano_roll_note_colours(c, white_row):
    """the colours of the notes themselves are in note_colours()"""
    c.color("midi_notebg", (109, 179, 66))
    c.color("midi_notefg", WHITE)
    c.color("midi_notemute", (128, 128, 128))
    c.color("midi_notemute_sel", (216, 216, 216))
    c.color("midi_itemctl", BLACK)
    c.color("midi_editcurs", PLAYHEAD)
    # thin bars at the edge: there are notes further up or down
    c.color("midi_ofsn", lighten(white_row, 0.12))
    c.color("midi_ofsnsel", lighten(white_row, 0.27))
    # names and velocities on the notes: light, on selected notes (which are light) dark
    c.color("midifont_col_light_unsel", WHITE)
    c.color("midifont_col_dark_unsel", WHITE)
    c.raw("midifont_mode_unsel", draw_mode(0.85))
    c.color("midifont_col_light", (20, 20, 20))
    c.color("midifont_col_dark", (20, 20, 20))
    c.raw("midifont_mode", draw_mode(1))
    c.raw("cc_chase_drawmode", draw_mode(0.35))


# ---------------- Lists, score, explorer ----------------


def lists(c):
    """genlist: all lists, with the colours of swell/build.py. midieditorlist: the event list. Its rows alternate in Logic 13 between
    #191919 and #141414, REAPER has one colour; its lines keep them apart. selbg: selected, seliabg: selected in a window that is not
    active"""
    if is_dark13(c):
        text = (222, 222, 222)
        inactive = (0, 46, 76)
        general = dict(bg=(23, 23, 23), fg=text, grid=(34, 34, 34), selbg=(0, 60, 100))
        events = dict(bg=(23, 23, 23), fg=WHITE, grid=(32, 32, 32), selbg=(0, 60, 99))
        second_row = events["bg"]
    else:
        text = c.p["text"]
        background = darken(c.p["panel"], 0.25)
        grid = lighten(background, 0.08)
        inactive = lighten(background, 0.16)
        general = dict(bg=(47, 47, 47), fg=text, grid=grid, selbg=(38, 104, 176))
        events = dict(bg=background, fg=text, grid=grid, selbg=(38, 98, 176))
        second_row = lighten(background, 0.05)

    for name, colours in (("genlist", general), ("midieditorlist", events)):
        c.color(name + "_bg", colours["bg"])
        c.color(name + "_fg", colours["fg"])
        c.color(name + "_grid", colours["grid"])
        c.color(name + "_selbg", colours["selbg"])
        c.color(name + "_selfg", WHITE)
        c.color(name + "_seliabg", inactive)
        c.color(name + "_seliafg", WHITE)
    c.color("genlist_hilite", (120, 190, 255))
    c.color("genlist_hilite_sel", WHITE)
    c.color("midieditorlist_bg2", second_row)
    c.color("midieditorlist_fg2", events["fg"])
    c.color("midieditorlist_selbg2", events["selbg"])
    c.color("midieditorlist_selfg2", WHITE)


def score(c):
    """black on Logic's light paper, the cycle a little darker"""
    c.color("score_bg", (255, 255, 244))
    c.color("score_fg", BLACK)
    c.color("score_sel", (0, 104, 181))
    c.color("score_timesel", (246, 242, 214))
    c.color("score_loop", (201, 150, 1))


def media_explorer(c):
    c.color("col_explorer_sel", WHITE)
    c.raw("col_explorer_seldm", draw_mode(0.25))
    c.color("col_explorer_seledge", WHITE)
    c.color("explorer_grid", (150, 150, 150))
    c.color("explorer_pitchtext", WHITE)


# ---------------- Docker and windows ----------------


def docker(c):
    """the tabs of docked windows"""
    panel = c.p["panel"]
    if is_dark13(c):
        # The tabs of Logic's settings windows. Not its blue ones: a docker without tabs has a thin line of docker_selface
        shadow, selected, tab = (20, 20, 20), (70, 70, 70), (47, 47, 47)
        text, background = (222, 222, 222), (38, 38, 38)
    else:
        shadow, selected, tab = darken(panel, 0.45), lighten(panel, 0.14), darken(panel, 0.18)
        text, background = c.p["text_dim"], tab
    c.color("docker_shadow", shadow)
    c.color("docker_selface", selected)
    c.color("docker_unselface", tab)
    c.color("docker_text", text)
    c.color("docker_text_sel", WHITE)
    c.color("docker_bg", background)
    c.color("windowtab_bg", background)


def window_colour(c):
    return (37, 37, 37) if is_dark13(c) else (62, 62, 62)


def old_windows(c):
    """REAPER's old window colours, light grey in every theme, and the row and column under the mouse in the routing matrix"""
    face = window_colour(c)
    text = (222, 222, 222) if is_dark13(c) else (232, 232, 232)
    # with bit 31 REAPER fills the empty places of the main window from the theme, else with the system's window colour (light on macOS
    # and Windows)
    c.raw("col_main_bg", kit.native(face) - 2**31)
    c.color("col_main_text", text)
    c.color("col_main_editbk", (23, 23, 23) if is_dark13(c) else (41, 41, 41))
    c.color("io_text", text)
    c.color("io_3dhl", lighten(face, 0.12))
    c.color("io_3dsh", lighten(face, 0.07))
    c.color("col_routinghl1", (200, 200, 200))
    c.color("col_routinghl2", c.p["accent"])


def wiring(c):
    """The wiring diagram (Logic has none): REAPER's lavender and teal become the theme's plug-in blue and output greys. rest.py writes the
    other half of these keys"""
    face = window_colour(c)
    c.color("wiring_fader", (0, 90, 158))
    c.color("wiring_parent", (70, 70, 70))
    c.color("wiring_media", (34, 78, 46))
    c.color("wiring_recitem", (96, 36, 36))
    c.color("wiring_recinput", (128, 44, 44))
    c.color("wiring_tbg", face)
    c.color("wiring_border", lighten(face, 0.3))
    c.color("wiring_grid", lighten(face, 0.03))
    c.color("wiring_grid2", lighten(face, 0.05))


# ---------------- Pictures: regions ----------------


def region_background(c):
    """One flat colour with a dark line at the bottom (2 pixels), like the gaps between Logic's regions. REAPER puts the colour of the
    region below it. A selected region has a light title band and a light outline. The gap at the left is the colour col_mi_left, see
    items_in_detail: here it would be two pixels wide from 150 % on, and notes would stick out into it."""
    inside = (1, 0, 24, 38)
    light = (255, 255, 255, 191)

    def shape(pen):
        pen.rect(0, 0, 24, 40, c.p["arrange"])
        pen.rect(0, -4, 24, 40, (0, 0, 0, 220), r=3, corners=(False, False, False, True))
        pen.rect(*inside, CLEAR, r=2)

    def draw(pen, scale):
        shape(pen)
        # the row at the top stays, REAPER's field behind the title begins there
        pen.rect(0, 3, 1, 36, CLEAR)

    def outline(pen):
        shape(pen)
        pen.rect(*inside, light, r=2)
        pen.rect(2, 1, 23, 37, CLEAR, r=1)

    def draw_selected(pen, scale):
        band = (*SELECTED, 191)
        outline(pen)
        pen.rect(1, 0, 24, 14, band, r=2, corners=(True, True, False, False))
        pen.rect(0, 3, 1, 14, band)
        pen.rect(0, 14, 1, 36, light)

    # The theme alone: REAPER writes the name above the region then, and the band would be an empty bar
    def draw_selected_alone(pen, scale):
        outline(pen)
        pen.rect(0, 3, 1, 36, light)

    c.img("item_bg.png", 24, 40, draw, nine=(3, 3, 3, 4))
    c.img("item_bg_sel.png", 24, 40, draw_selected_alone, nine=(3, 3, 3, 4))
    names = [kit.image_path("item_bg_sel.png", scale) for scale in kit.SCALES]
    c.alone_files.update({name: c.files[name] for name in names})
    c.img("item_bg_sel.png", 24, 40, draw_selected, nine=(3, 15, 3, 4))
    names += [kit.image_path("item_bg.png", scale) for scale in kit.SCALES]
    for image in [c.files[name] for name in names] + list(c.alone_files.values()):
        clear_to_grey(image)


def clear_to_grey(image):
    """On muted regions REAPER ignores the transparency of the edge parts, so the clear pixels are a middle grey instead of black. Without
    the pink border"""
    pixels = image.load()
    for y in range(1, image.height - 1):
        for x in range(1, image.width - 1):
            if pixels[x, y][3] == 0:
                pixels[x, y] = (140, 140, 140, 0)


def region_buttons(c):
    """The small buttons in the title of a region: a dark translucent plate with a white sign, coloured when active."""
    p = c.p

    def button(name, draw_sign, fill=None):
        def draw(pen, scale, state):
            plate = shade(fill, state, 0.14, 0) if fill else (0, 0, 0, (80, 120, 150)[state])
            pen.rect(0.5, 0.5, 13.5, 13.5, plate, r=3)
            draw_sign(pen)

        c.hidpi_states(f"item_{name}.png", 14, 14, draw)

    def draw_mute(pen):
        pen.text(7, 7.2, "M", 9.5, WHITE)

    def draw_fx(pen):
        pen.text(7, 7.2, "FX", 8, WHITE)

    def draw_unlocked(pen):
        pen.rect(3.5, 6.5, 10.5, 11.5, WHITE, r=1)
        pen.arc(4.6, 1.2, 9.4, 7.4, 180, 360, WHITE, 1.3)
        pen.rect(4.6, 5.2, 5.9, 7, WHITE)

    def draw_locked(pen):
        pen.rect(3.5, 6.5, 10.5, 11.5, WHITE, r=1)
        pen.arc(4.6, 2.4, 9.4, 8.6, 180, 360, WHITE, 1.3)
        pen.rect(4.6, 5.2, 5.9, 7, WHITE)
        pen.rect(8.1, 5.2, 9.4, 7, WHITE)

    def draw_notes(pen):
        """lines of text"""
        for y, end in ((4.3, 10), (7, 10), (9.7, 8)):
            pen.line([(4, y), (end, y)], WHITE, 1.1)

    def draw_envelope(pen):
        pen.line([(3, 10), (5.7, 5), (8.3, 8.2), (11, 3.8)], WHITE, 1.2)

    def draw_group(pen):
        """two links of a chain"""
        pen.oval(2.4, 4.7, 7.6, 9.3, None, WHITE, 1.2)
        pen.oval(6.4, 4.7, 11.6, 9.3, None, WHITE, 1.2)

    def draw_pool(pen):
        """a sheet in front of another one"""
        pen.rect(3, 3, 8.6, 8.6, None, r=1, line=WHITE, lw=1.1)
        pen.rect(5.6, 5.6, 11.2, 11.2, WHITE, r=1)

    def draw_dots(pen):
        for x in (3.9, 7, 10.1):
            icons.dot(pen, x, 7, 0.95, WHITE)

    button("mute_off", draw_mute)
    button("mute_on", draw_mute, p["mute"])
    button("lock_off", draw_unlocked)
    button("lock_on", draw_locked, (70, 70, 70))
    button("note_off", draw_notes)
    button("note_on", draw_notes, p["accent"])
    button("fx_off", draw_fx)
    button("fx_on", draw_fx, c.track["fx"])
    button("env_off", draw_envelope)
    button("env_on", draw_envelope, p["slot_read"])
    button("group", draw_group)
    button("group_sel", draw_group, p["accent"])
    button("pooled", draw_pool)
    button("pooled_on", draw_pool, p["accent"])
    button("props", draw_dots)
    button("props_on", draw_dots, p["accent"])


def edit_cursor_on_track(c):
    """on the selected track; flat, so without the bracket of REAPER's theme"""
    c.img("cursor_seltrack.png", 3, 3, lambda pen, scale: pen.rect(0, 0, 3, 3, PLAYHEAD))


# ---------------- Pictures: colours of the notes ----------------
# REAPER reads the colours of notes from a picture (midi_note_colormap, and midi_score_colormap in rest.py). Each column is one colour:
# 12 pitch classes, 128 velocities, one for muted notes, 16 channels. The rows go from the top to the bottom of a note: 0 to 63 normal,
# 64 its border, 65 to 128 selected, 129 its border.

NOTE_MAP_SIZE = (12 + 128 + 1 + 16, 130)
NOTE_BORDER, NOTE_BORDER_SELECTED = 64, 129
LOUDEST = 12 + 127  # column of the highest velocity

# (velocity, hue in degrees), measured in Logic 13. All its colours have the same strength, only the hue goes with the velocity
VELOCITY_HUES = (
    (0, 262),
    (11, 239),
    (19, 219),
    (25, 208),
    (32, 196),
    (58, 152),
    (64, 141),
    (70, 131),
    (76, 118),
    (80, 98),
    (83, 91),
    (97, 54),
    (104, 34),
    (113, 22),
    (120, 15),
    (126, 10),
    (127, 9),
)


def velocity_hue(velocity):
    for (v0, hue0), (v1, hue1) in zip(VELOCITY_HUES, VELOCITY_HUES[1:]):
        if velocity <= v1:
            return hue0 + (hue1 - hue0) * (velocity - v0) / (v1 - v0)


def note_hues(hue_of_velocity):
    """the hue of each column, None for muted notes"""
    pitch_classes = [i * 30 for i in range(12)]
    velocities = [hue_of_velocity(v) for v in range(128)]
    # neighbours are far apart
    channels = [(i * 5 + 6) % 16 * 22.5 for i in range(16)]
    return [*pitch_classes, *velocities, None, *channels]


def note_colours(c):
    """a selected note is light and keeps its colour as border"""
    image = Image.new("RGBA", NOTE_MAP_SIZE)
    for x, hue in enumerate(note_hues(velocity_hue)):
        border_shade = 0.55
        if hue is None:
            normal, selected = (128, 128, 128), (216, 216, 216)
            border_shade = 0.4
        elif x == LOUDEST:  # Logic paints it in bright red
            normal, selected = (255, 51, 50), (255, 190, 188)
        else:
            normal, selected = hsv(hue, 0.64, 0.70), hsv(hue, 0.245, 1)

        for y in range(image.height):
            if y == NOTE_BORDER:
                colour = darken(normal, border_shade)
            elif y < NOTE_BORDER or y == NOTE_BORDER_SELECTED:
                colour = normal
            else:
                colour = selected
            image.putpixel((x, y), (*colour, 255))
    c.files["midi_note_colormap.png"] = image


# ---------------- Pictures: fixed lanes ----------------


def chevron_button(c, name, height, chevron, line=None):
    def draw(pen, scale, state):
        ink = c.p["text"] if state else c.p["text_dim"]
        pen.line(chevron, ink, 1.6)
        if line:
            pen.line(line, ink, 1.4)

    c.states(name + ".png", 20, height, draw)


def lane_size_buttons(c):
    down = [(5.5, 8), (10, 12.5), (14.5, 8)]
    right = [(8, 5.5), (12.5, 10), (8, 14.5)]
    small = [(5.5, 6), (10, 10.5), (14.5, 6)]
    chevron_button(c, "fixed_lanes_big", 20, down)
    chevron_button(c, "fixed_lanes_small", 20, small, line=[(6, 14), (14, 14)])
    chevron_button(c, "fixed_lanes_one", 20, right)
    chevron_button(c, "fixed_lanes_hidden", 20, right)


def lane_play_buttons(c):
    p = c.p

    def button(name, colour, ink):
        def draw(pen, scale, state):
            pen.rect(3, 5, 17, 19, shade(colour, state, 0.15, 0), r=3)
            pen.poly([(8, 8.5), (13.5, 12), (8, 15.5)], ink)

        def draw_indicator(pen, scale, state):
            pen.oval(1.5, 1.5, 6.5, 6.5, colour)

        c.states(name + ".png", 20, 24, draw)
        c.states(name + "_indicator.png", 8, 8, draw_indicator)

    button("lane_solo_off", p["button"], p["text"])
    button("lane_solo_on", p["solo"], (24, 24, 24))
    chevron_button(c, "lane_solo_up", 16, [(5.5, 10.5), (10, 6), (14.5, 10.5)])
    chevron_button(c, "lane_solo_down", 16, [(5.5, 6), (10, 10.5), (14.5, 6)])


# ---------------- Pictures: scrollbars ----------------

BAR = 17  # width of a scrollbar
SCROLLBAR_GREYS = ((122, 122, 122), (150, 150, 150), (172, 172, 172))  # normal, hover, pressed


def scrollbars(c):
    """All parts of the scrollbars are in one picture, at places that REAPER knows. Pink marks give the parts that do not stretch. Ours
    have a thin round thumb on a flat groove."""
    groove = c.p["arrange"] if is_dark13(c) else darken(c.p["panel"], 0.28)
    sheet = Image.new("RGBA", (204, 238), (*groove, 255))
    for state, colour in enumerate(SCROLLBAR_GREYS):
        horizontal = scrollbar_thumb(167, BAR, colour, groove)
        vertical = scrollbar_thumb(BAR, 147, colour, groove)
        sheet.paste(horizontal, (0, 37 + BAR * state))
        sheet.paste(vertical, (BAR * state, 91))
        for row, sign in enumerate(("up", "left", "right", "down", "plus", "minus")):
            button = scrollbar_button(sign, colour, groove)
            sheet.paste(button, (116 + BAR * state, 121 + 20 * row))

    # thin lines that separate the parts
    line = (*darken(c.p["panel"], 0.5), 255)
    sheet.paste(line, (165, 101, 166, 118))
    sheet.paste(line, (143, 116, 160, 117))

    # each mark with its last pixel
    for x0, y0, x1, y1 in (
        (0, 35, 24, 35),
        (180, 35, 203, 35),
        (0, 89, 12, 89),
        (83, 89, 84, 89),
        (153, 89, 166, 89),
        (168, 37, 168, 65),
        (168, 209, 168, 237),
        (52, 91, 52, 96),
        (52, 164, 52, 165),
        (52, 231, 52, 237),
    ):
        sheet.paste(PINK, (x0, y0, x1 + 1, y1 + 1))
    for name in ("scrollbar.png", "scrollbar_2.png", "scrollbar_3.png"):
        c.files[name] = sheet


def scrollbar_part(width, height, groove, draw):
    """There is only one size of this picture, so it does not use c.img()"""
    image = Image.new("RGBA", (width * kit.SS, height * kit.SS), (*groove, 255))
    draw(Pen(image, kit.SS))
    return image.resize((width, height), Image.BOX)


def scrollbar_thumb(width, height, colour, groove):
    side, end = 4, 3  # what remains free
    margin_x, margin_y = (end, side) if width > height else (side, end)
    radius = (BAR - 2 * side) / 2

    def draw(pen):
        pen.rect(margin_x, margin_y, width - margin_x, height - margin_y, colour, r=radius)

    return scrollbar_part(width, height, groove, draw)


def scrollbar_button(sign, colour, groove):
    middle = BAR / 2
    triangles = {
        "up": ((middle, 5.5), (12.5, 11), (4.5, 11)),
        "down": ((middle, 11.5), (12.5, 6), (4.5, 6)),
        "left": ((5.5, middle), (11, 4.5), (11, 12.5)),
        "right": ((11.5, middle), (6, 4.5), (6, 12.5)),
    }

    def draw(pen):
        if sign in triangles:
            pen.poly(triangles[sign], colour)
        else:
            pen.rect(4.5, 7.75, 12.5, 9.25, colour)
        if sign == "plus":
            pen.rect(7.75, 4.5, 9.25, 12.5, colour)

    return scrollbar_part(BAR, BAR, groove, draw)
