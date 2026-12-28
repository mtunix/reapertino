"""Automation lane header, after Logic's: name and value in dark fields with coloured text, a white cross at the left that hides the lane. REAPER's lanes can do
more, so there are also a power switch at the left end of the name, a slider under the volume of the track, arm under its pan knob, learn and modulation."""

import math
from kit import mix, lighten, darken
from parts.tcp import (
    BH,
    KNOB,
    STEP,
    DEEP,
    PILL,
    NOCOLOR,
    box,
    buttons,
    cap,
    fade,
    fx_blue,
    half,
    indents,
    key,
    knob,
    look,
    rgba,
)

YELLOW, GREEN = (247, 227, 48), (40, 232, 76)  # Logic's colours for volume and pan


def images(c):
    p = c.p
    L = look(c)
    txt = p["text"]
    dim = p["text_dim"]
    off = L["off"]
    blue = fx_blue(c)
    W = (255, 255, 255)

    def power(on):
        def f(d, u, i):
            q = (lighten(blue, 0.12 * (i == 1)) + (255,)) if on else (255, 255, 255, off[i])
            d.rect(0, 0, 18, BH, q, r=4, corners=(True, False, False, True))
            g = W if on else dim
            d.arc(5.2, 4.7, 12.8, 12.3, -55, 235, g, 1.2)
            d.rect(8.4, 3.9, 9.6, 8.4, g)

        return f

    # "bypass off" = envelope active
    buttons(c, "envcp_bypass_off", 18, BH, power(1))
    buttons(c, "envcp_bypass_on", 18, BH, power(0))

    def arm(on):
        def f(d, u, i):
            d.rect(
                0,
                0,
                18,
                BH,
                (lighten(p["rec"], 0.12 * (i == 1)) + (255,)) if on else (255, 255, 255, off[i]),
                r=4,
            )
            d.oval(5.5, 5, 12.5, 12, W if on else mix(p["rec"], W, 0.15))

        return f

    buttons(c, "envcp_arm_off", 18, BH, arm(0))
    buttons(c, "envcp_arm_on", 18, BH, arm(1))
    for n, q in (("envcp_learn", None), ("envcp_learn_on", p["accent"])):
        key(c, n, "L", 18, BH, "l", q, sep=not q, size=10)

    def mod(on):
        def f(d, u, i):
            d.rect(
                0,
                0,
                18,
                BH,
                (p["accent"] + (255,)) if on else (255, 255, 255, off[i]),
                r=4,
                corners=(False, True, True, False),
            )
            d.line(
                [
                    (4 + j * 0.25, 8.5 - 3 * math.sin(j * 0.25 / 10 * 2 * math.pi))
                    for j in range(41)
                ],
                txt,
                1.2,
            )

        return f

    buttons(c, "envcp_parammod", 18, BH, mod(0))
    buttons(c, "envcp_parammod_on", 18, BH, mod(1))

    def hide(d, u, i):
        s = round(13 * u) / u
        x = (18 - s) / 2
        y = (BH - s) / 2
        m = s / 2
        g = p["header"]
        d.oval(
            x,
            y,
            x + s,
            y + s,
            (W, W, (190, 190, 190))[i] if i or c.variant == "dark13" else (225, 225, 225),
        )
        for a in (1, -1):
            d.line([(x + m - 2.6, y + m - 2.6 * a), (x + m + 2.6, y + m + 2.6 * a)], g, 1.3)

    buttons(c, "envcp_hide", 18, BH, hide)
    c.img("envcp_faderbg.png", 24, BH, lambda d, u: None)
    c.img("envcp_fader.png", 11, BH, lambda d, u: cap(c, d, u))
    c.img(
        "reapertino_pill_env.png",
        24,
        BH,
        lambda d, u: d.rect(0, 0, 24, BH, L["well"], r=BH / 2),
        (10, 8, 10, 8),
    )
    c.img(
        "reapertino_env_name.png",
        24,
        BH,
        lambda d, u: d.rect(0, 0, 24, BH, L["well"], r=4),
        (6, 6, 6, 6),
    )
    c.img(
        "reapertino_env_value.png",
        24,
        BH,
        lambda d, u: d.rect(0, 0, 24, BH, L["well"], r=1),
        (6, 6, 6, 6),
    )
    knob(c, "envcp_knob_stack.png")
    c.img("envcp_knob_small.png", KNOB, KNOB, lambda d, u: None)
    c.img("envcp_namebg.png", 12, 12, lambda d, u: None)
    for n, q in (("envcp_bg.png", "header"), ("envcp_bgsel.png", "header_sel")):
        c.img(n, 8, 8, lambda d, u, q=q: d.rect(0, 0, 8, 8, p[q]))
    fade(c, "reapertino_fade_env.png", L["well"])


def build(c):
    images(c)
    p = c.p
    L = look(c)
    dark = c.variant == "dark13"
    S = L["S"]
    band = L["band"]

    def code(k):
        q = lambda *v: box(k, *v)
        E = "envcp"
        o = [f"clear {E}.*", f"set {E}.size {q(408, 30, 120, 4)}"]
        a = o.append

        def flat(n, pos, col):
            a(f"custom {E}.custom.{n} '' 0 ''")
            a(f"set {E}.custom.{n} {pos}")
            a(f"set {E}.custom.{n}.color {col}")

        def pic(n, img, pos):
            a(f"custom {E}.custom.{n} '' 0 '' '{img}'")
            a(f"set {E}.custom.{n} {pos}")

        full = lambda col, al=255: f"[0 0 0 0 {rgba(col, al)}]"
        tint = "trackcolor_r trackcolor_g trackcolor_b 255"
        low = f"h<{k(18)} [0] "
        a(indents(c, k))
        # the number strip is that of the track, the lane begins beside it
        flat("bg", "[0 0 w h]", f"?env_selected {full(p['header_sel'])} {full(p['header'])}")
        if dark:
            flat(
                "col",
                f"[0 0 {k(S)} h]",
                f"?track_selected {full(p['header_sel'])} {full(p['header'])}",
            )
            flat(
                "sep",
                f"[{k(S)} 0 {k(1)} h]",
                f"?track_selected {full(L['line2'])} {full(L['edge'])}",
            )
        flat(
            "strip",
            f"[0 0 {k(5 if dark else S)} h]",
            f"?trackcolor_valid [0 0 0 0 {tint}] {full(NOCOLOR)}",
        )
        flat("line", f"+ [0 h w {k(1)}] [0 {-k(1)}]", full(L["line"]))
        around = []
        a("set le_open folderstate<0 + folderdepth folderstate folderdepth")
        if dark:
            a("set le_d folderstate==1 + lg_d 1 lg_d")
            flat("band", f"!le_d{{0}} [0] + [{k(S + 1)} 0 0 h] * [0 0 le_d] {k(STEP)}", full(band))
            around.append("band")
            for j in range(1, DEEP):
                flat(
                    f"rail{j}",
                    f"le_d{{0}}<={j} [0] [{k(S) + k(STEP) * j} 0 {k(1)} h]",
                    full(L["line2"]),
                )
                around.append(f"rail{j}")
        else:
            for j in range(DEEP):
                flat(
                    f"rail{j}",
                    f"le_open{{0}}<{j + 1} [0] {f'w<{k(210)} [0] ' if j else ''}+ [0 0 0 h] {q(S + 13 + STEP * j, 0, 1, 0)}",
                    "[0 0 0 0 255 255 255 80]",
                )
                around.append(f"rail{j}")
        # one row in the middle; a slider that finds no room in it stands below, when the lane is high enough
        # narrow lists: first the value goes, then arm, then the power switch. The name and the
        # cross stay
        a(f"set le_arm w<{k(170)} 0 1")
        # right end of the slider, as in the track header
        a(f"set le_r - w ?lg_ic{{0}} {k(37)} ?le_arm{{0}} {k(55)} {k(33)}")
        a("set le_vw - le_r lg_x")
        a(f"set le_vw le_vw{{0}}<{k(150)} 0 {k(60)}")
        a(f"set le_pw - - - le_r lg_x le_vw {k(12 + 84)}")
        a(f"set le_two le_pw{{0}}<{k(44)} h<{k(44)} 0 1 0")
        a(f"set le_pw ?le_two{{0}} - le_r lg_x .")
        a(f"set le_pw le_pw{{0}}>{k(PILL)} {k(PILL)} le_pw{{0}}<{k(44)} 0 .")
        # envelopes of plug-ins have long names
        a(f"set le_pw ?le_two{{0}} . envcp_type!=4 . le_pw{{0}}>{k(64)} {k(64)} .")
        a(half("le_y", f"?le_two{{0}} - h {k(39)} - h {k(18)}"))
        a(f"set le_y2 ?le_two{{0}} + le_y {k(20)} le_y")
        a(f"set le_px ?le_two{{0}} lg_x - le_r le_pw")
        a(f"set le_vx - - ?le_two{{0}} le_r ?le_pw{{0}} - le_px {k(6)} le_r le_vw 0")  # value
        # learn and modulation, envelopes of plug-ins only
        a(f"set le_fx envcp_type!=4 0 w<{k(330)} 0 {k(42)}")
        # name with the power switch
        a(f"set le_nw - - - le_vx ?le_vw{{0}} {k(6)} 0 lg_x le_fx")
        a(f"set le_pow le_nw{{0}}<{k(60)} 0 {k(18)}")
        nm = low + f"le_nw{{0}}<{k(24)} [0] "
        pic("name", "reapertino_env_name", f"{nm}+ [lg_x le_y le_nw] {q(0, 0, 0, BH)}")
        a(f"set {E}.bypass {nm}!le_pow{{0}} [0] + [lg_x le_y] {q(0, 0, 18, BH)}")
        a(f"set {E}.label {nm}+ + [lg_x le_y le_nw] [le_pow] - {q(6, 0, -10, BH)} [0 0 le_pow]")
        pic(
            "fade",
            "reapertino_fade_env",
            f"{nm}{E}.label{{2}}<{k(32)} [0] + + [{E}.label {E}.label] [{E}.label{{2}}] {q(-10, 1, 10, 15)}",
        )
        val = low + "!le_vw{0} [0] "
        pic("vbox", "reapertino_env_value", f"{val}+ [le_vx le_y le_vw] {q(0, 0, 0, BH)}")
        a(f"set {E}.value {val}+ [le_vx le_y le_vw] {q(0, 0, 0, BH)}")
        fx = low + "!le_fx{0} [0] "
        a(f"set {E}.learn {fx}+ + [lg_x le_y] [le_nw] {q(6, 0, 18, BH)}")
        a(f"set {E}.mod {fx}+ + [lg_x le_y] [le_nw] {q(24, 0, 18, BH)}")
        a(f"set {E}.arm {low}!le_arm{{0}} [0] + [w le_y] {q(-29, 0, 18, BH)}")
        a(
            f"set {E}.hide {low}?lg_ic{{0}} + [lg_ix] h<{k(48)} + [0 le_y] {q(-9, 0, 18, BH)} {q(-9, 4, 18, BH)} ?le_arm{{0}} + [w le_y] {q(-49, 0, 18, BH)} + [w le_y] {q(-27, 0, 18, BH)}"
        )
        pic(
            "pill",
            "reapertino_pill_env",
            f"{low}!le_pw{{0}} [0] + [le_px le_y2 le_pw] {q(0, 0, 0, BH)}",
        )
        a(f"set {E}.fader {low}!le_pw{{0}} [0] + [le_px le_y2 le_pw] {q(3, 0, -6, BH)}")
        a(f"set {E}.fader.fadermode [-1]")
        ink = f"envcp_type==0 [{rgba(YELLOW)}] envcp_type==1 [{rgba(GREEN)}] [{rgba(p['text'])}]"
        a(f"set {E}.label.color {ink}")
        a(f"set {E}.label.font [{k.font(3)}]")
        a(f"set {E}.label.margin [0 0 0 0 0]")
        a(f"set {E}.value.color {ink}")
        a(f"set {E}.value.font [{k.font(2)}]")
        a(f"set {E}.value.margin [{k(2)} 0 {k(2)} 0 0.5]")
        for n in (
            *(["custom.col"] if dark else []),
            *["custom." + n for n in around],
            "custom.strip",
            "custom.line",
            *(["custom.sep"] if dark else []),
            "custom.name",
            "label",
            "custom.fade",
            "custom.vbox",
            "value",
            "custom.pill",
            "fader",
            "bypass",
            "arm",
            "learn",
            "mod",
            "hide",
        ):
            a(f"front {E}.{n}")
        return "\n".join(o)

    c.rt(code)
