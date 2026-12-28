"""Automation lane header, after Logic's: name and value in dark fields with coloured text, a white cross at the left that hides the lane. REAPER's lanes can do
more, so there are also a power switch at the left end of the name, a slider under the volume of the track, arm under its pan knob, learn and modulation."""

import math
from kit import mix, lighten
from parts.tcp import (
    BH,
    KNOB,
    buttons,
    cap,
    fade,
    fx_blue,
    key,
    knob,
    look,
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
