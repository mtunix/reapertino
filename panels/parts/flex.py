"""Pictures and colours of the Flex panel, see features() in panels/build.py. Bars and buttons are those of the Step Sequencer (parts/steps.py)"""

from parts import icons

PRE = "fx_"
W = (255, 255, 255)
ln, dot, frame, head = icons.ln, icons.dot, icons.frame, icons.head


def fit(d):
    d.rect(0, 1, 1, 10, W, 0.5)
    d.rect(16, 1, 17, 10, W, 0.5)
    ln(d, [(4, 5.5), (13, 5.5)], W, 1.1)
    head(d, 2.4, 5.5, 180, W, 2.7)
    head(d, 14.6, 5.5, 0, W, 2.7)


def catch(d):
    d.rect(6.5, 2.6, 7.5, 13, W, 0.5)
    d.poly([(4.2, 0), (9.8, 0), (9.8, 1.6), (7, 4.6), (4.2, 1.6)], W)
    ln(d, [(10.2, 8.6), (14, 8.6)], W, 1.1)
    head(d, 15.6, 8.6, 0, W, 2.5)
    ln(d, [(0.8, 8.6), (3.8, 8.6)], W, 1.1)


def quantize(d):
    """hits that jump to their line"""
    d.rect(3, 0, 4, 13, W, 0.5)
    d.rect(13, 0, 14, 13, W, 0.5)
    ln(d, [(10, 3.5), (7.4, 3.5)], W, 1.1)
    head(d, 5.4, 3.5, 180, W, 2.4)
    ln(d, [(7, 9.5), (9.6, 9.5)], W, 1.1)
    head(d, 11.6, 9.5, 0, W, 2.4)


def small(d):
    [
        d.rect(2 * i, 4.5 - h, 2 * i + 1, 4.5 + h, W, 0.5)
        for i, h in enumerate((1.5, 3.4, 2, 4, 1.4))
    ]


def large(d):
    [d.rect(4 * i, 4.5 - h, 4 * i + 1.4, 4.5 + h, W, 0.5) for i, h in enumerate((2, 4.5, 3))]


def _grip(d, c, edge):
    d.poly([(0, 1.2), (1.2, 0), (7.8, 0), (9, 1.2), (9, 5.6), (4.5, 10), (0, 5.6)], edge)
    d.poly([(1, 1.6), (1.6, 1), (7.4, 1), (8, 1.6), (8, 5.2), (4.5, 8.6), (1, 5.2)], c)


def grip(d):
    _grip(d, (172, 172, 174), (12, 12, 12))


def grip_hand(d):
    _grip(d, (255, 176, 32), (12, 12, 12))


def grip_on(d):
    _grip(d, (255, 255, 255), (0, 122, 214))


def wave(d):
    [
        d.rect(4 * i, 15 - h, 4 * i + 2, 15 + h, W, 1)
        for i, h in enumerate((2, 5, 11, 7, 14, 9, 4, 8, 3, 1.6))
    ]


def pulled(d):
    ln(d, [(3, 3.5), (5.4, 3.5)], (160, 214, 198), 1.2)
    ln(d, [(9.6, 3.5), (12, 3.5)], (160, 214, 198), 1.2)
    head(d, 1, 3.5, 180, (160, 214, 198), 2.6)
    head(d, 14, 3.5, 0, (160, 214, 198), 2.6)


def squeezed(d):
    ln(d, [(0, 3.5), (3.4, 3.5)], (96, 168, 250), 1.2)
    ln(d, [(11.6, 3.5), (15, 3.5)], (96, 168, 250), 1.2)
    head(d, 5.8, 3.5, 0, (96, 168, 250), 2.6)
    head(d, 9.2, 3.5, 180, (96, 168, 250), 2.6)


def before(d):
    ln(d, [(5, 1), (1.5, 5), (5, 9)], W, 1.4)


def after(d):
    ln(d, [(1, 1), (4.5, 5), (1, 9)], W, 1.4)


PICTURES = dict(
    before=(6, 10, before),
    next=(6, 10, after),
    pulled=(15, 7, pulled),
    squeezed=(15, 7, squeezed),
    fit=(17, 11, fit),
    catch=(16, 13, catch),
    quantize=(17, 13, quantize),
    small=(9, 9, small),
    large=(10, 9, large),
    grip=(9, 10, grip),
    grip_hand=(9, 10, grip_hand),
    grip_on=(9, 10, grip_on),
    wave=(38, 30, wave),
)


def colours(dark, L, p):
    """good, off, bad: how far a hit is off. slow, quick: a part that is pulled or squeezed, not the colours of the numbers, and different for colour-blind eyes too. hand: moved by hand"""
    return dict(
        back=(20, 20, 20) if dark else (34, 34, 34),
        lane=(30, 30, 31) if dark else (48, 48, 48),
        ruler=(38, 38, 38) if dark else (62, 62, 62),
        rail=(25, 25, 26) if dark else (42, 42, 42),
        foot=(25, 25, 26) if dark else (42, 42, 42),
        edge=(8, 8, 8) if dark else (22, 22, 22),
        bar=(104, 104, 106) if dark else (124, 124, 124),
        beat=(70, 70, 72) if dark else (90, 90, 90),
        div=(47, 47, 48) if dark else (66, 66, 66),
        number=(178, 178, 180) if dark else (206, 206, 206),
        good=(150, 150, 153) if dark else (184, 184, 184),
        off=(255, 184, 46),
        bad=(255, 92, 72),
        hand=(255, 176, 32),
        slow=(160, 214, 198),
        quick=(52, 140, 240),
        line=(226, 226, 228),
        ghost=(150, 150, 155),
        pic=(26, 26, 27) if dark else (52, 52, 52),
        pic_line=(92, 92, 94) if dark else (118, 118, 118),
    )
