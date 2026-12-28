"""Arrange view, ruler, regions, piano roll, lists and everything else that is only colours, fonts and a few images."""

import colorsys
from PIL import Image
from kit import Pen, mix, lighten, darken, native, PINK
from parts.tcp import fx_blue

CYCLE = (155, 128, 0)  # Logic 13's cycle strip
FONTS = (9, 10, 11, 12, 14)  # px of WALTER font 1-5; 6-10 and 11-15 are the 150% and 200% copies


# REAPER draw mode: opacity 0..1, blend mode (0 normal, 1 add, 3 multiply, 4 overlay, 5
# hue/saturation/value)
def dm(alpha, mode=0):
    return 0x20000 | round(alpha * 256) << 8 | mode


# edit cursor: Logic's playhead while it stands still
def cursor(c):
    return (188,) * 3


def build(c):
    p = c.p
    W = (255, 255, 255)
    K = (0, 0, 0)
    dark = c.variant == "dark13"
    c.head(f"""
peaksedges 0
tcp_showborders 0
tcp_folderindent 0
tcp_heights 1 24 44 66
tcp_master_minheight 24
envcp_min_height 24
tcp_vol_zeroline 00000000
tcp_pan_zeroline 00000000
tcp_width_zeroline 00000000
tcp_vupeakwidth 2
no_meter_reclbl 1
item_volknobfg FFFFFFFF FFFFFFFF FFFFFFFF
misc_dpi_translate 50 100
misc_dpi_translate 134 150
misc_dpi_translate 174 200""")
    # fonts
    for i, f in enumerate((1, 1.5, 2)):
        for n, px in enumerate(FONTS):
            c.font(f"user_font{i * 5 + n}", round(px * f))
    c.font("lb_font", 11)
    c.font("lb_font2", 12)
    c.font("tl_font", 11)
    c.font("mi_font", 11)
    C, R = c.color, c.raw
    bg = p["arrange"]
    txt = p["text"]
    dim = p["text_dim"]
    panel = p["panel"]
    ruler = lighten(p["ruler"], 0.08) if not dark else p["ruler"]
    note = W
    # window parts around the arrange view
    C("col_main_bg2", p["header"] if dark else panel)
    C("col_main_text2", txt)
    C("col_main_textshadow", panel)
    C("col_main_3dhl", panel)
    C("col_main_3dsh", p["header_line"])
    C("col_main_resize2", p["accent"])
    C("col_tracklistbg", p["header"] if dark else panel)
    C("col_tcp_text", txt)
    C("col_tcp_textsel", W)
    C("col_seltrack", p["header_sel"])
    C("col_seltrack2", p["header"])
    C("tcplocked_color", K)
    R("tcplocked_drawmode", dm(0.35))
    C("pinned_track_gap", p["header_line"])
    C("tcp_pinned_track_gap", p["header_line"])
    R("tcp_pinned_track_gap_mode", dm(1))
    # lanes and grid: Logic's grid is lighter than the background, also where it crosses the regions
    C("col_arrangebg", bg)
    C("arrange_vgrid", bg)
    C("col_tr1_bg", bg)
    C("col_tr2_bg", bg)
    C("selcol_tr1_bg", p["arrange_alt"])
    C("selcol_tr2_bg", p["arrange_alt"])
    # Logic 13 has lighter lines between the tracks, 11 and 12 darker ones
    line = lighten(bg, 0.045) if dark else darken(bg, 0.13)
    for k in ("col_tr1_divline", "col_tr2_divline", "col_envlane1_divline", "col_envlane2_divline"):
        C(k, line)
    for k, a in (("2", 0.13), ("3", 0.06), ("", 0.05)):
        C("col_gridlines" + k, W)
        R("col_gridlines" + (k or "1") + "dm", dm(a))
    C("guideline_color", W)
    R("guideline_drawmode", dm(0.5))
    C("track_lane_tabcol", p["button"])
    C("track_lanesolo_tabcol", p["solo"])
    C("track_lanesolo_text", (170, 170, 170))
    C("track_lane_gutter", K)
    R("track_lane_gutter_drawmode", dm(0.15))
    # cursors, selections
    # the playhead that runs is white and two pixels wide; REAPER blinks between the two colours, so
    # both are the same
    cur = cursor(c)
    C("col_cursor", cur)
    C("col_cursor2", cur)
    C("playcursor_color", W)
    R("playcursor_drawmode", dm(1))
    C("mouseitem_color", W)
    R("mouseitem_mode", dm(0.25))
    # also the outline of the playhead's handle; menus/reapertino_control_bar_state.lua turns it
    # grey while Cycle is off
    C("col_tl_bgsel", W)
    R("timesel_drawmode", dm(0.03))
    C("col_tl_bgsel2", CYCLE if dark else p["cycle"])
    C("marquee_fill", W)
    R("marquee_drawmode", dm(0.15))
    C("marquee_outline", (210, 210, 210))
    C("marqueezoom_fill", p["accent"])
    R("marqueezoom_drawmode", dm(0.2))
    C("marqueezoom_outline", p["accent"])
    C("areasel_fill", W)
    R("areasel_drawmode", dm(0.17))
    C("areasel_outline", W)
    R("areasel_outlinemode", dm(0.5))
    C("linkedlane_fill", p["accent"])
    R("linkedlane_fillmode", dm(0.14))
    C("linkedlane_outline", p["accent"])
    R("linkedlane_outlinemode", dm(0.9))
    # ruler, markers, tempo
    # one colour for bar numbers, bar lines, beat ticks and the outline of the cycle strip; the
    # second is for numbered beats
    C("col_tl_bg", ruler)
    C("col_tl_fg", (172, 172, 172))
    C("col_tl_fg2", (120, 120, 120))
    # Logic's global tracks: grey lanes, dark lines between them
    lane, gap = ((48, 48, 48), (13, 13, 13)) if dark else ((69, 69, 69), (46, 46, 46))
    C("region_lane_bg", lane)
    C("marker_lane_bg", gap)
    C("ts_lane_bg", ruler if dark else darken(ruler, 0.18))
    C("ruler_header_text", dim)
    C("region", (78, 84, 92))
    C("region_lane_text", txt)
    C("region_edge", gap)
    C("region_edge_sel", W)
    C("marker", (116, 116, 116))
    C("marker_lane_text", txt)
    C("marker_edge", lane)
    C("marker_edge_sel", W)
    C("col_tsigmark", (120, 130, 140))
    C("ts_lane_text", dim)
    C("timesig_sel_bg", p["accent"])
    # regions (media items)
    grey = (110, 116, 122)
    for k in ("col_mi_bg", "col_mi_bg2"):
        C(k, grey)
    # a selected region on a track without a colour; white would hide its white waveform. REAPER's
    # field behind the name has this colour too and would be a dark box on the light band of
    # item_bg_sel.png, so install.py switches it off (peaksedges)
    for k in ("col_tr1_itembgsel", "col_tr2_itembgsel"):
        C(k, grey)
    R("itembg_drawmode", dm(1))
    C("col_mi_label", W)
    C("col_mi_label_sel", (30, 32, 36))
    C("col_mi_label_float", (215, 215, 215))
    C("col_mi_label_float_sel", W)
    # waveforms and notes: REAPER mixes in a quarter of the track colour, that is Logic's pale tint
    for k in ("col_tr1_peaks", "col_tr2_peaks", "col_tr1_ps2", "col_tr2_ps2"):
        C(k, W)
    for k in ("col_peaksedge", "col_peaksedge2", "col_peaksedgesel", "col_peaksedgesel2"):
        C(k, note)
    for k in ("col_peaksfade", "col_peaksfade2"):
        C(k, lighten(grey, 0.4))
    C("col_mi_fades", W)
    # fader groove of a track with armed automation, half mixed over the groove of mcp.py: 1 while
    # REAPER writes, 2 in Read, 3 in Touch, Latch and Write when nothing is written.
    # Track and automation lane sliders have a transparent groove and do not show it
    groove = (10, 10, 10) if dark else (57, 57, 57)
    C("col_fadearm", (190, 40, 36))
    C("col_fadearm2", groove)
    C("col_fadearm3", groove)
    C("fadezone_color", W)
    R("fadezone_drawmode", dm(0.20))
    C("fadearea_color", W)
    R("fadearea_drawmode", dm(0))
    C("col_mi_fade2", W)
    R("col_mi_fade2_drawmode", dm(0))
    # the item image has its own edge
    for k in ("col_mi_left", "col_mi_leftsel"):
        C(k, K)
        R(k + "b", dm(0))
    C("item_grouphl", W)
    C("col_offlinetext", (60, 60, 60))
    C("selitem_tag", W)
    C("selitem_dot", W)
    C("activetake_tag", p["accent"])
    # stretch markers, also those of the Flex panel: quiet, a quantized region has one at each hit.
    # The handles stay to be dragged, the numbers are dark so that they do not mix with the waveform
    C("col_stretchmarker", W)
    for k in (
        "col_stretchmarker_h0",
        "col_stretchmarker_h1",
        "col_stretchmarker_h2",
        "col_stretchmarker_b",
    ):
        C(k, (200, 204, 210))
    R("col_stretchmarkerm", dm(0.3))
    C("col_stretchmarker_text", (60, 64, 70))
    C("col_stretchmarker_tm", p["cycle"])
    C("take_marker", p["cycle"])
    C("take_marker_sel", p["accent"])
    # muted tracks: one overlay for the lane and its regions. The colour of the lane half over it
    # keeps the lane as it is, and the regions get dark in their own colour. Grey ones
    # as in Logic (blend mode 5) come only with a black lane, and dark track colours vanish in it
    C("mute_overlay_col", p["arrange"])
    R("mute_overlay_mode", dm(0.55))
    # blend mode 5 changes hue, saturation and value (128 = as it is): Logic shows unused takes in grey
    C("inactive_take_overlay_col", (128, 0, 76))
    R("inactive_take_overlay_mode", dm(1, 5))
    C("locked_overlay_col", K)
    R("locked_overlay_mode", dm(0.12))
    C("auto_item_unsel", (120, 120, 120))
    # envelopes: volume yellow, pan green, mute blue as on Logic's lanes
    vol, pan = (255, 238, 95), (96, 205, 110)
    for k in ("col_env1", "col_env2", "env_trim_vol", "env_item_vol", "col_env7", "col_env9"):
        C(k, vol)
    for k in ("col_env3", "col_env4", "env_item_pan", "col_env8", "col_env10"):
        C(k, pan)
    for k in ("env_track_mute", "env_sends_mute", "env_item_mute"):
        C(k, p["mute"])
    for k, v in (
        ("col_env5", (210, 140, 230)),
        ("col_env6", (120, 200, 230)),
        ("env_item_pitch", (120, 200, 230)),
        ("col_env11", (120, 200, 230)),
        ("col_env12", (235, 150, 60)),
        ("col_env13", (90, 175, 235)),
        ("col_env14", (235, 120, 150)),
        ("col_env15", (165, 140, 240)),
        ("col_env16", (90, 210, 190)),
    ):
        C(k, v)
    # meters without own image
    C("col_vuclip", p["rec"])
    C("col_vutop", (226, 60, 44))
    C("col_vumid", (232, 200, 50))
    C("col_vubot", (78, 200, 92))
    C("col_vudoint", K)
    R("col_vudoint", 0)
    C("col_vuintcol", (47, 47, 48) if not dark else darken(p["well"], 0.16))
    C("col_vumidi", mix((78, 200, 92), p["strip"], 0.6))
    C("col_vuind1", p["well"])
    C("col_vuind2", (40, 90, 46))
    C("col_vuind3", (78, 200, 92))
    C("col_vuind4", (232, 200, 50))
    C("vu_gr_bgcol", p["well"])
    C("vu_gr_fgcol", (235, 170, 60))
    # piano roll. Rows of the white and the black keys, the line under every C, measured in Logic 13
    # and 11. The area under the notes takes the colour of the ruler
    white, black, octave = (
        ((45, 45, 45), (35, 35, 35), (69, 69, 69))
        if not dark
        else ((35, 35, 35), (14, 14, 14), (51, 51, 51))
    )
    C("midi_rulerbg", ruler if not dark else (29, 29, 29))
    C("midi_rulerfg", (214, 214, 214))
    C("midi_trackbg1", white)
    C("midi_trackbg2", black)
    C("midi_trackbg_outer1", darken(white, 0.35))
    C("midi_trackbg_outer2", darken(black, 0.35))
    C("midi_inline_trackbg1", white)
    C("midi_inline_trackbg2", black)
    # bar, beat, division
    for k, a in (("2", 0.10), ("3", 0.07), ("1", 0.055)):
        C("midi_grid" + k, W)
        R("midi_griddm" + k, dm(a))
    C("midi_gridhc", W)
    R("midi_gridhcdm", dm(0.05))
    C("midi_gridh", K)
    R("midi_gridhdm", dm(0.10))
    C("midioct", octave)
    C("midioct_inline", octave)
    # row of the last touched note: Logic marks none, so barely visible
    C("midi_selpitch1", lighten(white, 0.035))
    C("midi_selpitch2", lighten(black, 0.035))
    # Logic shows the cycle in the ruler only
    C("midi_selbg", W)
    R("midi_selbg_drawmode", dm(0.03))
    C("midi_leftbg", panel)
    C("midi_noteon_flash", (102, 151, 207))
    # REAPER draws the white keys a quarter darker when their red is above 192. 3: the key under the
    # mouse, and the lines between white keys
    C("midi_pkey1", (192, 195, 197))
    C("midi_pkey2", (35, 35, 35))
    C("midi_pkey3", (102, 112, 128))
    C("midi_ccbut", p["button"])
    C("midi_ccbut_text", txt)
    C("midi_ccbut_arrow", txt)
    C("midi_endpt", (130, 130, 130))
    C("midi_notebg", (109, 179, 66))
    C("midi_notefg", W)
    C("midi_notemute", (128, 128, 128))
    C("midi_notemute_sel", (216, 216, 216))
    C("midi_itemctl", K)
    C("midi_editcurs", cur)
    # thin bars at the edge: there are notes further up or down
    C("midi_ofsn", lighten(white, 0.12))
    C("midi_ofsnsel", lighten(white, 0.27))
    # names and velocities on the notes: light, on selected notes (which are light) dark
    C("midifont_col_light_unsel", W)
    C("midifont_col_dark_unsel", W)
    R("midifont_mode_unsel", dm(0.85))
    C("midifont_col_light", (20, 20, 20))
    C("midifont_col_dark", (20, 20, 20))
    R("midifont_mode", dm(1))
    R("cc_chase_drawmode", dm(0.35))
    # lists, tabs, explorer
    lst = darken(panel, 0.25)
    sel = (38, 98, 176)
    for a in ("genlist", "midieditorlist"):
        C(a + "_bg", lst)
        C(a + "_fg", txt)
        C(a + "_grid", lighten(lst, 0.08))
        C(a + "_selbg", sel)
        C(a + "_selfg", W)
        C(a + "_seliabg", lighten(lst, 0.16))
        C(a + "_seliafg", W)
    C("genlist_hilite", (120, 190, 255))
    C("genlist_hilite_sel", W)
    C("midieditorlist_bg2", lighten(lst, 0.05))
    C("midieditorlist_fg2", txt)
    C("midieditorlist_selbg2", sel)
    C("midieditorlist_selfg2", W)
    # as the lists of swell/build.py
    if dark:
        C("genlist_bg", (23, 23, 23))
        C("genlist_fg", (222, 222, 222))
        C("genlist_grid", (34, 34, 34))
        C("genlist_selbg", (0, 60, 100))
        C("genlist_seliabg", (0, 46, 76))
    else:
        C("genlist_bg", (47, 47, 47))
        C("genlist_selbg", (38, 104, 176))
    # event list: the rows of Logic alternate between 191919 and 141414, REAPER has one colour; its
    # lines keep them apart
    if dark:
        C("midieditorlist_bg", (23, 23, 23))
        C("midieditorlist_bg2", (23, 23, 23))
        C("midieditorlist_grid", (32, 32, 32))
        C("midieditorlist_selbg", (0, 60, 99))
        C("midieditorlist_selbg2", (0, 60, 99))
        C("midieditorlist_seliabg", (0, 46, 76))
        C("midieditorlist_fg", W)
        C("midieditorlist_fg2", W)
    # score: black on Logic's light paper, the cycle a little darker
    C("score_bg", (255, 255, 244))
    C("score_fg", K)
    C("score_sel", (0, 104, 181))
    C("score_timesel", (246, 242, 214))
    C("score_loop", (201, 150, 1))
    C("col_explorer_sel", W)
    R("col_explorer_seldm", dm(0.25))
    C("col_explorer_seledge", W)
    C("explorer_grid", (150, 150, 150))
    C("explorer_pitchtext", W)
    tab = darken(panel, 0.18)
    C("docker_shadow", darken(panel, 0.45))
    C("docker_selface", lighten(panel, 0.14))
    C("docker_unselface", tab)
    C("docker_text", dim)
    C("docker_text_sel", W)
    C("docker_bg", tab)
    C("windowtab_bg", tab)
    # the tabs of Logic's settings windows. Not its blue ones: a docker without tabs has a thin line
    # of docker_selface
    if dark:
        C("docker_shadow", (20, 20, 20))
        C("docker_selface", (70, 70, 70))
        C("docker_unselface", (47, 47, 47))
        C("docker_text", (222, 222, 222))
        C("docker_bg", (38, 38, 38))
        C("windowtab_bg", (38, 38, 38))
    # REAPER's old window colours (light grey in every theme) and the row and column under the mouse
    # in the routing matrix
    face, ink, well = (
        ((37, 37, 37), (222, 222, 222), (23, 23, 23))
        if dark
        else ((62, 62, 62), (232, 232, 232), (41, 41, 41))
    )
    # with bit 31 REAPER fills the empty places of the main window from the theme, else with the
    # system's window colour (light on macOS and Windows)
    C("col_main_bg", face)
    c.raw("col_main_bg", c.colors["col_main_bg"] - 2**31)
    C("col_main_text", ink)
    C("col_main_editbk", well)
    C("io_text", ink)
    C("io_3dhl", lighten(face, 0.12))
    C("io_3dsh", lighten(face, 0.07))
    C("col_routinghl1", (200, 200, 200))
    C("col_routinghl2", p["accent"])
    # wiring diagram (Logic has none): REAPER's lavender and teal become the theme's plug-in blue and output greys
    for k, v in (
        ("fader", (0, 90, 158)),
        ("parent", (70, 70, 70)),
        ("media", (34, 78, 46)),
        ("recitem", (96, 36, 36)),
        ("recinput", (128, 44, 44)),
        ("tbg", face),
        ("border", lighten(face, 0.3)),
        ("grid", lighten(face, 0.03)),
        ("grid2", lighten(face, 0.05)),
    ):
        C("wiring_" + k, v)
    images(c, note)


def item_icons(c):
    """small status buttons in the title of a region: dark translucent plate, white sign; coloured when active"""
    p = c.p
    W = (255, 255, 255)

    def lock(d, g, on):
        d.rect(3.5, 6.5, 10.5, 11.5, g, r=1)
        d.arc(4.6, 2.4 if on else 1.2, 9.4, 8.6 if on else 7.4, 180, 360, g, 1.3)
        d.rect(4.6, 5.2, 5.9, 7, g)
        on and d.rect(8.1, 5.2, 9.4, 7, g)

    def note(d, g, on):
        d.line([(4, 4.3), (10, 4.3)], g, 1.1)
        d.line([(4, 7), (10, 7)], g, 1.1)
        d.line([(4, 9.7), (8, 9.7)], g, 1.1)

    def env(d, g, on):
        d.line([(3, 10), (5.7, 5), (8.3, 8.2), (11, 3.8)], g, 1.2)

    def link(d, g, on):
        d.oval(2.4, 4.7, 7.6, 9.3, None, g, 1.2)
        d.oval(6.4, 4.7, 11.6, 9.3, None, g, 1.2)

    def dots(d, g, on):
        [d.oval(x - 0.95, 6.05, x + 0.95, 7.95, g) for x in (3.9, 7, 10.1)]

    def pool(d, g, on):
        d.rect(3, 3, 8.6, 8.6, None, r=1, line=g, lw=1.1)
        d.rect(5.6, 5.6, 11.2, 11.2, g, r=1)

    def word(t, z):
        return lambda d, g, on: d.text(7, 7.2, t, z, g)

    signs = (
        ("mute_off", word("M", 9.5), None),
        ("mute_on", word("M", 9.5), p["mute"]),
        ("lock_off", lock, None),
        ("lock_on", lock, (70, 70, 70)),
        ("note_off", note, None),
        ("note_on", note, p["accent"]),
        ("fx_off", word("FX", 8), None),
        ("fx_on", word("FX", 8), fx_blue(c)),
        ("env_off", env, None),
        ("env_on", env, p["slot_read"]),
        ("group", link, None),
        ("group_sel", link, p["accent"]),
        ("pooled", pool, None),
        ("pooled_on", pool, p["accent"]),
        ("props", dots, None),
        ("props_on", dots, p["accent"]),
    )
    for n, sign, q in signs:

        def draw(d, i):
            d.rect(
                0.5,
                0.5,
                13.5,
                13.5,
                (lighten(q, 0.14 * (i == 1)) + (255,)) if q else (0, 0, 0, (80, 120, 150)[i]),
                r=3,
            )
            sign(d, W, q)

        for z, suf in ((1, ""), (2, "_hidpi")):
            o = Image.new("RGBA", (42 * z, 14 * z))
            for i in range(3):
                o.paste(c._render(14, 14, z, lambda im, f: draw(Pen(im, f), i)), (14 * z * i, 0))
            c.files[f"item_{n}{suf}.png"] = o


def images(c, note):
    p = c.p
    bg = p["arrange"]
    edge = (0, 0, 0, 220)

    def item(sel):
        # one flat colour with a dark line at the left (1 pixel) and at the bottom (2), like the
        # gaps between Logic's regions. A selected region has a light title band and a light
        # outline.
        def f(d, u):
            box = (1, 0, 24, 38)
            d.rect(0, 0, 24, 40, bg)
            d.rect(0, -4, 24, 40, edge, r=3, corners=(False, False, False, True))
            d.rect(*box, (0, 0, 0, 0), r=2)
            if sel:
                d.rect(*box, (255, 255, 255, 191), r=2)
                d.rect(2, 1, 23, 37, (0, 0, 0, 0), r=1)
                d.rect(1, 0, 24, 14, (255, 255, 255, 191), r=2, corners=(True, True, False, False))

        return f

    c.img("item_bg.png", 24, 40, item(0), (3, 3, 3, 4))
    c.img("item_bg_sel.png", 24, 40, item(1), (3, 15, 3, 4))
    # on muted regions REAPER ignores the transparency of the edge parts, so give the clear pixels a
    # middle grey instead of black
    for k in list(c.files):
        if k.endswith(("item_bg.png", "item_bg_sel.png")):
            im = c.files[k]
            px = im.load()
            for y in range(1, im.size[1] - 1):
                for x in range(1, im.size[0] - 1):
                    if px[x, y][3] == 0:
                        px[x, y] = (140, 140, 140, 0)
    # selection shows by the light title band and outline
    c.img("item_seldot.png", 4, 4, lambda d, u: None)
    # edit cursor on the selected track; flat, so without the default bracket
    c.img("cursor_seltrack.png", 3, 3, lambda d, u: d.rect(0, 0, 3, 3, cursor(c)))
    item_icons(c)
    # note colours: 12 pitch classes, 128 velocities, muted, 16 channels. Rows 0-63: normal, from
    # the top to the bottom of a note, 64: its border; 65-128 and 129: selected.
    # Measured in Logic 13: all colours have the same strength, only the hue goes with the velocity.
    # A selected note is light and keeps its colour as border
    stops = (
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
    hsv = lambda h, s, v: tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h % 360 / 360, s, v))

    def vel(v):
        for (a, x), (b, y) in zip(stops, stops[1:]):
            if v <= b:
                return x + (y - x) * (v - a) / (b - a)

    hues = (
        [i * 30 for i in range(12)]
        + [vel(v) for v in range(128)]
        + [None]
        + [(i * 5 + 6) % 16 * 22.5 for i in range(16)]
    )
    m = Image.new("RGBA", (157, 130))
    for x, h in enumerate(hues):
        # Logic paints the highest velocity in bright red
        q, on = (
            ((128, 128, 128), (216, 216, 216))
            if h is None
            else ((255, 51, 50), (255, 190, 188))
            if x == 139
            else (hsv(h, 0.64, 0.70), hsv(h, 0.245, 1))
        )
        for y in range(130):
            m.putpixel(
                (x, y),
                (
                    q
                    if y < 64
                    else darken(q, 0.4 if h is None else 0.55)
                    if y == 64
                    else on
                    if y < 129
                    else q
                )
                + (255,),
            )
    c.files["midi_note_colormap.png"] = m

    # fixed lanes: size chevron and lane play buttons
    def chev(a, b=None):
        def f(d, u, i):
            q = p["text"] if i else p["text_dim"]
            d.line(a, q, 1.6)
            if b:
                d.line(b, q, 1.4)

        return f

    down = [(5.5, 8), (10, 12.5), (14.5, 8)]
    right = [(8, 5.5), (12.5, 10), (8, 14.5)]
    for n, a, b in (
        ("big", down, None),
        ("small", [(5.5, 6), (10, 10.5), (14.5, 6)], [(6, 14), (14, 14)]),
        ("one", right, None),
        ("hidden", right, None),
    ):
        c.states(f"fixed_lanes_{n}.png", 20, 20, chev(a, b))

    def lane(on):
        def f(d, u, i):
            q = p["solo"] if on else p["button"]
            d.rect(3, 5, 17, 19, lighten(q, 0.15) if i == 1 else q, r=3)
            d.poly([(8, 8.5), (13.5, 12), (8, 15.5)], (24, 24, 24) if on else p["text"])

        return f

    for n, o in (("off", 0), ("on", 1)):
        c.states(f"lane_solo_{n}.png", 20, 24, lane(o))
        c.states(
            f"lane_solo_{n}_indicator.png",
            8,
            8,
            lambda d, u, i, o=o: d.oval(1.5, 1.5, 6.5, 6.5, p["solo"] if o else p["button"]),
        )
    for n, a in (
        ("up", [(5.5, 10.5), (10, 6), (14.5, 10.5)]),
        ("down", [(5.5, 6), (10, 10.5), (14.5, 6)]),
    ):
        c.states(f"lane_solo_{n}.png", 20, 16, chev(a))
    # scrollbars: thin round thumb on a flat groove (fixed 204x238 sprite, pink marks give the parts
    # that do not stretch)
    groove = p["arrange"] if c.variant == "dark13" else darken(p["panel"], 0.28)
    o = Image.new("RGBA", (204, 238), groove + (255,))

    def thumb(x, y, w, h, t):
        s = Image.new("RGBA", (w * 6, h * 6), groove + (255,))
        k = 4
        r = (min(w, h) - 2 * k) / 2
        Pen(s, 6).rect(
            3 if w > h else k,
            k if w > h else 3,
            w - (3 if w > h else k),
            h - (k if w > h else 3),
            t,
            r=r,
        )
        o.paste(s.resize((w, h), Image.BOX), (x, y))

    for i, t in enumerate(((122, 122, 122), (150, 150, 150), (172, 172, 172))):
        thumb(0, 37 + 17 * i, 167, 17, t)
        thumb(17 * i, 91, 17, 147, t)
        for j, g in enumerate(("up", "left", "right", "down", "plus", "minus")):
            s = Image.new("RGBA", (17 * 6, 17 * 6), groove + (255,))
            d = Pen(s, 6)
            a = 8.5
            tri = {
                "up": ((a, 5.5), (12.5, 11), (4.5, 11)),
                "down": ((a, 11.5), (12.5, 6), (4.5, 6)),
                "left": ((5.5, a), (11, 4.5), (11, 12.5)),
                "right": ((11.5, a), (6, 4.5), (6, 12.5)),
            }
            if g in tri:
                d.poly(tri[g], t)
            else:
                d.rect(4.5, 7.75, 12.5, 9.25, t)
                if g == "plus":
                    d.rect(7.75, 4.5, 9.25, 12.5, t)
            o.paste(s.resize((17, 17), Image.BOX), (116 + 17 * i, 121 + 20 * j))
    for y in range(101, 118):
        for x in range(163, 168):
            o.putpixel((x, y), darken(p["panel"], 0.5) + (255,) if x == 165 else groove + (255,))
    for x in range(143, 160):
        for y in range(114, 118):
            o.putpixel((x, y), darken(p["panel"], 0.5) + (255,) if y == 116 else groove + (255,))
    for y, r in ((35, ((0, 24), (180, 203))), (89, ((0, 12), (83, 84), (153, 166)))):
        for a, b in r:
            for x in range(a, b + 1):
                o.putpixel((x, y), PINK)
    for x, r in ((168, ((37, 65), (209, 237))), (52, ((91, 96), (164, 165), (231, 237)))):
        for a, b in r:
            for y in range(a, b + 1):
                o.putpixel((x, y), PINK)
    for n in ("scrollbar.png", "scrollbar_2.png", "scrollbar_3.png"):
        c.files[n] = o
