"""Original 32-pixel desktop icons for Vaporwave '98."""
from functools import lru_cache

import cairo


# A dot is transparent. Upper- and lowercase letters index different shades.
_PALETTE = {
    "K": 0x000000, "W": 0xFFFFFF, "w": 0xDFDFDF, "s": 0xC0C0C0,
    "g": 0x808080, "G": 0x404040, "v": 0x001F44, "b": 0x0000FF,
    "B": 0x000080, "a": 0x1084D0, "A": 0x95BEFE, "c": 0x12D8F8,
    "t": 0xADFFFF, "C": 0x147E9F, "p": 0x91D4FF, "P": 0x087EC6,
    "R": 0x003880, "l": 0x60DEF0, "r": 0x005C96, "f": 0xFF503F,
    "n": 0xFF9530, "O": 0xCD6514, "N": 0x873C1B, "y": 0xFFD832,
    "Y": 0xFFF79A, "x": 0x5DF78B,
}

_SPRITES = {
    "trash": (
        "................................",
        "............vvv.......GG........",
        "...........vwWWvvv..GGGYG.......",
        ".........GvwwwwWWvGGGYYWYG......",
        ".......GGvwwggwwwGGYYWWYYG......",
        ".....KKGWWvwwwgggGYYWYgYYYG.....",
        "....KWGWWWAvwwwwGGYWYgYYYGK.....",
        "...KWGGWWAWWvvwwGYWYgYYYGsWK....",
        "...KWGWWAWWWWvvGYYYgYYGssGWK....",
        "...KWGGWWWWWWWvvGGWGGGsvGGWK....",
        "...KGwwGGGGGGGWGvvGGGGGwggKK....",
        "...KgGGwwwwwwwwwwwwgggggKKgK....",
        "...KgWWGGGGGGGGggggWWKKssGgK....",
        "....KWgssWwwwWWWWWswssssgGg.....",
        "....KWsgwWwwwwBBBBwsssBssGK.....",
        "....KWgssWwwBBaaaaBBsBBsGgK.....",
        "....KWsgwWwBacccBBaBBbBsGgK.....",
        "....KgWssWwacBwwBBBaBbBsGgK.....",
        "....KgWgsWBcBwwwwsBbbBBsGgK.....",
        "....KgWsswawwwwwwBbbbbBsGgK.....",
        "....KgWgssaaaaabBBBBBBBgGgK.....",
        "....KKWsswbbbbbwwwssscssGgK.....",
        ".....KWgssbbBbwwwswccbsGgK......",
        ".....KWsgwbBbBbccccbBssGgK......",
        ".....KggsWBbwbBbbbbBsssGgK......",
        ".....KgswwbwwwbBBBBssssGgK......",
        ".....KKgswwwwwwwwswsssGgKK......",
        "......KKggswwwwwwwssGGgKK.......",
        "........KKgsssgggGGGggKK........",
        "..........KKKKKKKKKKKK..........",
        "................................",
        "................................",
    ),
    "home": (
        "................................",
        "................................",
        "................................",
        "........KKKK.........BBG........",
        "....KKKKYYYYK.....BBtGGGG.......",
        "..KKYYYYyyynYK.BBBGGGWWGGG......",
        ".KKYnyyynnnnBBBtGGWWWwwwvvK.....",
        ".KYnynnnnBBBtGGWWWwwwvvvWWv.....",
        ".KYynnBBBBGGWWWwwwvvvWWWWWWv....",
        ".KYyBBBtGWWWwwssvvWWWWssWWWWv...",
        ".KYyBtGWWwwssvWWWWssssWWWWKKKK..",
        ".KYyBtGWwsvWWWssssWKKKKKKYYYYOK.",
        ".KYyBtGWvWWWKKKKKKWWWWYYYyyyyOK.",
        ".KYyBtGWKKKKWWWWWWYyyyyyyyyyyKK.",
        ".KYyBtGKWWWWyyyyyyvvfNyyyyyyOK..",
        ".KYyBtKYyyyyyyyyyvpvvNyYyyyyOK..",
        ".KYyntKYyyyyyyyvvpvffvyyYyynKK..",
        ".KYyntKYyyyyyyvppvvvvfvyyyynK...",
        ".KYynKYyyyyyyvpfvvYvvvfvyynOK...",
        ".KYynKYyyyyvvfvvWYYtavvyyynOK...",
        ".KYynKYyyyvvfvvCCBYaaYNnynnKK...",
        ".KYynKYyyyyvvYWBCBYYYNnynynK....",
        ".KYyKYyyyyynNWYBCBYYYNynynOK....",
        ".KYnKYyynYnyNYYBBBNNNNnnnnKK....",
        ".KYnKYyYynynNNNNNnynnnNNNNK.....",
        ".KYnKYnynynynynnNNNNNNOKKKK.....",
        ".KOKYnnnynnnnNNNOOKKKKKK........",
        "..KKYOnnnNNNNKKKKKK.............",
        "...KKONNNKKKK...................",
        "....KKKK........................",
        "................................",
        "................................",
    ),
    "music": (
        "................................",
        "................................",
        ".........KsWWWWWWsK.............",
        ".......KsWWPlaabbWWsK...........",
        "......KwWnnpllabbccWWK..........",
        ".....sWWWynPllabbcttWws.........",
        "....KWwWWWnpPlabcctWwwwK........",
        "...KWssWwWynplabctWwwwwsK.......",
        "...sWWWWWWWwPwawctwwsssws...KK..",
        "..KWWgsWswwGWWWGwwwssssswKKKppK.",
        "..KWgsgWswGWssswGwsssAKKKpppWPK.",
        "..sWsssgsGWsKKKswGwKKKKppPPPPPK.",
        ".KWwsssssGWKK.KKsKKKpppPPPPPPPK.",
        ".KWwwwwwwWsK...KsKWWPPPPPPPPRRK.",
        ".KswwwwwwGsK...KgKpPPPPPPRRRpRK.",
        ".KswAAAAAGwsKKKsgKpPPPPRRRRKpRK.",
        ".KGwAAAsswGwsssgGKpPRRRRKKKKpRK.",
        "..GAssssswwGGwGGwKpPRKsgwG.KpRK.",
        "..KsssssWwtwbwlwnKpPKsswsK.KpRK.",
        "..KGwswWwWtcbalPnKpPKswsGK.KpRK.",
        "...KgwwwWtccbalpPKpPKwsGKKKKpRK.",
        "...KGgwWttcbballpKpPKwsKKRpppRK.",
        "....KGgwtccbballPKpPKGKRPWPPPRK.",
        ".....KGggcwbbaalpKpPKGKRpPPPPRK.",
        "......KKGggwawKKKKpPKKKRRRPRRK..",
        ".......KKKGGKKPpppRPK..RRRRKK...",
        ".........KKKKPWPPPPPK..KKKKK....",
        "...........KRpPPPPPRK...........",
        "...........KKRPPPPRK............",
        "............KRRRRKK.............",
        ".............KKKKK..............",
        "................................",
    ),
    "pictures": (
        "................................",
        ".....................KK.........",
        "..................KKWWK.........",
        "...............KKWWWWWKK........",
        "............KKKWWWWGGWWK........",
        ".........KKKWWWWWGGbbWWK........",
        "......KKKWWWWWtYbbbbbGWWK.......",
        "...KKKKWWWWttYYYYYbbbbWWK.......",
        ".KKKWWWWcttbbYYYYYYbbbGWKK......",
        ".KWWWWKKKKKKKKKKKKKKKKKKKKKKKKK.",
        "..WWttKWWWWWWWWWWWWWWWWWWWWWWWK.",
        "..KWvvKWGGGGGGGGGGGGGGGGGGGGGgK.",
        "..vvvWKWGBWBBBBBBBBBBBBBBBWBGgK.",
        ".vvWGGKWGrrrrrrrrWrrrYrrrrrrGgK.",
        ".vWGGxKWGlKKrlrKKlrYYYYYrlWlGgK.",
        "..WGxxKWGKPPKKKPPKYYYYYYYPPPGgK.",
        "..vWxxKWGPKKKKKKKPYYYYYYYPPPGgK.",
        "..vWGxKWGpKpKKKKpKnnnnnnnnppGgK.",
        "...WGxKWGKpKpKpKpKyyyyyyypppGgK.",
        "...vWxKWGnnKnKnnnnfffffffnnnGgK.",
        "...vWxKWGCCtCKKCCCWWWWWWCCCCGgK.",
        "....WGKWGvvbcbKbctcYYYctcbcbGgK.",
        "....vGKWGvvvvvKCCCtCppppCtCvGgK.",
        "....vWKWGvvvvvvKvvvPPPbbbvvvGgK.",
        ".....WKWGvvvvvvKvvvvvbbbvvvvGgK.",
        ".....vKWWWWWWWWWWWWWWWWWWWWWWgK.",
        ".....vKWsssssssssssssssssssssgK.",
        "......KgggggggggggggggggggggggK.",
        "......KKKKKKKKKKKKKKKKKKKKKKKKK.",
        "................................",
        "................................",
        "................................",
    ),
    "terminal": (
        "................................",
        "................................",
        "........KKKKKKKKKKKKKKKKKKK.....",
        "......KKKWWWWWWWWWWWWWWWWWGK....",
        ".....KKWWwwwwwwwwwwWwwwwwssGK...",
        "...KKWWwwwwwwwwwwwwwwwwwssssgK..",
        "..KsWWWWWWWWWWWWWWWWWWWssssggK..",
        "..KWwwwwwwwwwwwwwwwwwwsgsggggK..",
        "..KWsGGGGGGGGGGGGGGGGgsggggGgK..",
        "..KWsGKKKKKKKKKKKKKKKWsgggGggK..",
        "..KWsGKBWBBBKKKKKKKKKWsggGgGgK..",
        "..KWsGKBCCCCCCKKKKKKKWsgggGggK..",
        "..KWsGKBCtKKKKKKKKKKKWsggGgGK...",
        "..KWsGKBCxttKKKKKKKKKWsgggGgK...",
        "..KWsGKBCKxxtKKKKKKKKWsggGgGK...",
        "..KWsGKKKxxtKKKKKKKKKWsgggGgK...",
        "..KWsGKKKtKKKtttccKKKWsggGggK...",
        "..KWsGKKKKKKKKKKKKKKKWsgggggK...",
        "..KWsGKKKKKKKKKKKKKvKWsggggKK...",
        "..KWsGKKKKKKKKKKKKKKKWsggggK....",
        "..KWsWWWWWWWWWWWWWWWWWsgggK.....",
        "..KWsgggggssssssssGxGssggKK.....",
        "..KssssssssssssssssssssGKKK.....",
        "...KGGGGGGGGGGGGGGGGGGGKKGGK....",
        "...KKKKKKKKKKKKKKKKKKKKKGGGGK...",
        "...KWWWWWWWWWWWWWWWWWWWWWGGGK...",
        "...KWsGGWsssssggggggggssgGGGK...",
        "...KWsGxWsGGssKKKKKKKKsGgGGGK...",
        "...KWsWWWsssssWWWWWWWWssgGGKK...",
        "...KsggggggggggggggggggggKKK....",
        "....KKKKKKKKKKKKKKKKKKKKKK......",
        "................................",
    ),
}


@lru_cache(maxsize=len(_SPRITES) + 1)
def _surface(key):
    """Paint each native-size sprite once, including its offset shadow."""
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
    ctx = cairo.Context(tile)
    ctx.set_antialias(cairo.ANTIALIAS_NONE)
    if key == "panels":
        from chrome import _icon
        ctx.scale(2, 2)
        _icon(ctx, key)
        return tile
    pixels = _SPRITES[key]
    ctx.set_source_rgba(0.06, 0.02, 0.14, 0.50)
    for y, row in enumerate(pixels):
        for x, code in enumerate(row):
            if code != ".":
                ctx.rectangle(x + 1, y + 1, 1, 1)
    ctx.fill()
    for y, row in enumerate(pixels):
        for x, code in enumerate(row):
            if code == ".":
                continue
            rgb = _PALETTE[code]
            ctx.set_source_rgb((rgb >> 16) / 255, ((rgb >> 8) & 255) / 255, (rgb & 255) / 255)
            ctx.rectangle(x, y, 1, 1)
            ctx.fill()
    return tile


def draw(area, cr, w, h, key):
    """GTK drawing callback. Pass a sprite name as the set_draw_func data."""
    scale = max(1, min(w, h) // 32)
    tile = _surface(key)
    cr.save()
    cr.translate((w - 32 * scale) // 2, (h - 32 * scale) // 2)
    cr.scale(scale, scale)
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
