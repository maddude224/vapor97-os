"""Windows Memphis taskbar metrics, bitmap lettering and menu icons.

All coordinates use a 28-pixel bar. The caller can scale the entire context
and divide pointer positions by the same factor on high density monitors.
"""
from functools import lru_cache
from pathlib import Path

import cairo
import display_type as font
from display_controls import BLACK, WHITE, GRAY, LIGHT, SILVER, NAVY, bevel, focus_rect, rect

HEIGHT = 28
QUICK = ("web", "mail", "notes")

_COLORS = {
    "!": 0x9090cf, "#": 0x90cfcf, "$": 0x9f0000, "%": 0x9f6000, "&": 0x9fcfcf,
    "(": 0xafaf90, ")": 0xcf0000, "*": 0x9fffff, "+": 0xcf9090, ",": 0xcf9f60,
    "-": 0xcf90cf, "/": 0xff0060, "0": 0x60ffff, "1": 0x707070, "2": 0x800000,
    "3": 0x800080, "4": 0x900060, "5": 0x906000, "6": 0x906060, "7": 0x906090,
    "8": 0x909060, "9": 0x909090, ":": 0xff9fcf, ";": 0xff5050, "<": 0xcfcf90,
    "=": 0xcf9f00, ">": 0xcfcf9f, "?": 0xff00ff, "@": 0x90cf90, "A": 0x30609f,
    "B": 0x000080, "C": 0x3060cf, "D": 0x3060ff, "E": 0x309fcf, "F": 0x404040,
    "G": 0x008000, "H": 0x600000, "I": 0x600060, "J": 0x600090, "K": 0x000000,
    "L": 0x606000, "M": 0x606060, "N": 0x606090, "O": 0x6060cf, "P": 0x6060ff,
    "Q": 0x609000, "R": 0x609060, "S": 0x808080, "T": 0x609090, "U": 0x609f9f,
    "V": 0x609fcf, "W": 0xffffff, "X": 0x609fff, "Y": 0x808000, "Z": 0x60cfff,
    "[": 0xffcf00, "]": 0xffcf9f, "^": 0x9f9f60, "_": 0xcf3000, "a": 0x000060,
    "b": 0x0000ff, "c": 0x000090, "d": 0x00009f, "e": 0x00309f, "f": 0x006000,
    "g": 0x00ff00, "h": 0x006060, "i": 0x00609f, "j": 0x0060cf, "k": 0x008080,
    "l": 0x009000, "m": 0x009060, "n": 0x009fcf, "o": 0x009fff, "p": 0x00cfff,
    "q": 0x101010, "r": 0xff0000, "s": 0xc0c0c0, "t": 0x00ffff, "u": 0x30009f,
    "v": 0x3000cf, "w": 0x303060, "x": 0x30309f, "y": 0xffff00, "z": 0x3030cf,
    "{": 0xffff9f, "}": 0xffffcf, "~": 0x5f5f5f,
}

# Native pixel maps measured from the two supplied Windows references.
# Entries are (canvas size, left inset, top inset, rows), with dots transparent.
_GLYPHS = {
    "new": (32, 5, 1, (
        "...LQ5QL5LYQ5Q5LQ5LYYQ5Q5QK", "..5y.y.y.y.y.y.y.y.yy.y.y5K",
        "..QWWWWWWWWWWWWWWWWWWWWWLQK", "..Ly.y.y.y.y.y.y.y.yy.y.Y5K",
        "..L.y.y.y.y.y.y.y.y..y.yQ7K", "..8W1W1WNW1WNW1WNW1WW1W17RK",
        "..NWWWWWWWWWWWWWWWWWWWWWR7K", "..8WWW......WWWWWWW..WWW7RK",
        "..1WWWWWWWWWWWWWWWWWWWWWR7K", "..RWWWWWWWWWWWWWWWWWWWWW7RK",
        "..RWWWWWWWWWWWWWWWWWWWWWR7K", "..7WWW...............WWW7RK",
        "..8WWW...............WWW7RK", "..RWWWWWWWWWWWWWWWWWWWWWR7K",
        "..7WWW...............WWW7RK", "..MWWWWWWWWWWWWWWWWWWWWWR7K",
        "..RWWWWWWWWWWWWWWWWWWWWW7RK", "..RWWW...............WWWR7K",
        "..7WWWWWWWWWWWWWWWWWWWWW7RK", "..1WWW...............WWWR7K",
        "..RWWWWWWWWWWWWWWWWWWWWW7RK", "..NWWW...............WWWR7K",
        ".1WWWWWWWWWWWWWWWWWWWWW7.RK", ".1WWWWWWWWWWWWWWWWWWWWWR-7K",
        ".1WWWWWWWWWWWWWWWWWWWWW6.RK", "NWWWWWWWWWWWWWWWWWWWWWR..NK",
        "T6R7R7R7R7R6T6T6R7R77R7.N8K", ".1......................MSK",
        ".R7R7R7R7R7MT6111N8N1S11.SK", "...1.....................K.",
        ".+.T6R7R7R111111118N8N111..",
    )),
    "open": (32, 1, 5, (
        "......................+KKK.....", "......................K...K...K",
        ".....................K.....K.KK", "............................KKK",
        ".1WWWWWWWR.<-.#+.-<#.......KKKK", "1WW.y.y.WW7RNR6SMT6N6T61..KKKKK",
        "1W.y.y.y.WWWWWWWWWWWWWWWK......", "NWy.y.y.y.y.y.y.y.y.y.y.K......",
        "8W.y.y.y.y.y.y.y.y.y.y.yK......", "1W.y.y.y.y#y-y#y.y.y.y.yK......",
        "6Wy.y.y.y.y.y.y-y.y-y#y.K......", "NW.y.y.y.yK1T6T1RNR7R711S1S1S1S",
        "RWy.y-y.yKW.y.y.y.y.y.y..y.y.yK", "7W.y.y#yKW.y.y.y-y.y.y.yy.y.yK.",
        "RWy.y.yKW.y.y.y.y.y.y.y..y.yK..", "NW.y.yKW.y.y.y.y.y.y.y!yy.yK...",
        "8Wy.yKW.y.y-y#y-y#y.y.y..yK....", "MW.yKW.y.y.y.y.y.y-y.y.yyK.....",
        "TWyKW.y.y.y.y.y.y.y.y.y.K......", "6WKW.y.y.y.y.y.y.y#y.y.y.......",
        "RK.....-#.!..#-.#-.....K.......", "KKKKKKKKKKKKKKKKKKKKKKK........",
    )),
    "favorites": (32, 5, 7, (
        "...1111N8N8............", ".1y.y.y.y.y.1..........",
        "1............N8N8N8N1..", "1WWWWWWWWWWWWWWWWWWWWK.",
        "NWy.y.y.y.y.y.y.y.y..LK", "8W.y.y.y.y.y.y.y.y.yyYK",
        "NWy.y.y!y.yby.y.y.y..YK", "8W.y.y.yby.b.yby.y.yyLK",
        "NWy.y.y..bybyby.y.y..YK", "1W.y!y.y.ybbby.y.y!yyLK",
        "8Wy.y.ybbbbybbbby.y..YK", "NW.y.y.y.ybbby.y.y.yyYK",
        "1Wy.y.y.ybybyby.y.y..YK", "1W.y.y.yby.b.yby.y.yyLK",
        "SWy.y.y.y.yby.y.y.y..YK", "1W.y.y!y.y.y.y.y.y.yyLK",
        "NWy!y.y.y.y.y.y.y.y!.YK", "8N8N8N8N8N1111N11N8NNYK",
        ".KKKKKKKKKKKKKKKKKKKKK.",
    )),
    "documents": (32, 5, 6, (
        "............1..........", "...........1.K.........",
        "..........1WW.K........", "....1WWWSWWWbWW.K......",
        "...1W.y1WWWbWbWW.K11...", "...SWyNWWWbWbWbWW.KyL..",
        "...1W8WWWbWbWbWbWW.KLK.", ".N1...............W.YK.",
        "MWWWWWWWWWWWWWWWWWKWKK.", "8.y.y.y.y.y.y.y.y.KW.K.",
        "Ny.y.y.y.y.y.y.y.y1KW.K", ".1y.y!y.y.y.y.y.y.yK.K.",
        ".1.y.y.y.y.y.y.y.y.NKK.", ".1y.y.y.y.y!y.y.y.y.LK.",
        "..Ny.y.y!y.y.y!y.y.yYK.", "..8.y.y.y.y.y.y.y.y.KK.",
        "..My.y.y.y.y.y.y.y.yKK.", "...Ny.y.y.y.y.y.y.y.KK.",
        "...8.y!y.y.y.y.y.y.y1K.", "...NLYYYLLYLYLYLYLLLLK.",
        "...<KKKKKKKKKKKKKKKKK..",
    )),
    "settings": (32, 5, 5, (
        "1111111111111111K......", "N..............SK......",
        "8..111111S1W...1K......", "1..SKKKKKK.W...SK......",
        "8.!8KWWWW..W...1K......", "1..8KWK.KW.1S1S1K......",
        "1..NKWWKWWSWWW.KK......", "1.<1KKYL..1S18NKK.11...",
        "1..SWYyWKK1W.N8KKKyW...", "1....LWyWYSW.1NKYyWy...",
        "1....KYWyW1W.S8KyWyY...", "1...1KYWWKSW.N8KKyWY...",
        "1.YLYYyWKW1W.8NKWKyWKK.", "1.LyWyWyWKSW.1SKKyWyyWK",
        "1.KYYYYWyWKKKKKKyWyKYYK", "1.KYYYKYWyWyWyWyWyYKYYK",
        "1.KYYKyWyKKYyWYKKWyWYYK", "1..KKYYyKYYYWyKYYYWYKK.",
        "KKKKKYyKYYYYyWKYYYYYK..", ".....LyKYKKYYYKKKYYY...",
        ".....YyKK..YYYK..KYY...", "......KK...KYYK...KK...",
        "...........KKKK........",
    )),
    "find": (32, 5, 5, (
        "......118N8N8N8N8N8....", "......SWWWWWWWWWWWNK...",
        "......1.WWWWWWWWWW8N...", "....N8N1..WWWWWWWW1.K..",
        "..11.t.thK..WWWWWW1WNK.", ".1tW.<t.tkK..WWWWWKKKKK",
        "TWWW..t.t.kK.<WWWWWW..K", "1tWt.t.16ThK..WWWWWW..K",
        "TWWW..t.t.kK11......W.K", "6tWt.t.117mK..WWWWWWW.K",
        ".1tW..t.t.KN11......W.K", ".1.t.t.t.hKK..WWWWWWW.K",
        "..8N<-t.mK.8KT1.....W.K", ".#-.KKKKKW.KBK..WWWWW.K",
        "......1.N.K.baK61...W.K", "......1.<7bthbBK..WWW.K",
        "......RWWWRbtkbBK..WW.K", "......1WWWWBbtkbBK..W.K",
        "......SWWWWWBbtkbBK.W.K", "......6......abtkbBK..K",
        "......TKKKKKKKBbtkbKKKK", "...............abtbK...",
        "................KKK....",
    )),
    "help": (32, 6, 5, (
        ".........-I3K.........", ".........4S3IKK.......",
        "........IN33333KK.....", ".......JS4333333IKK...",
        "......I6J333YyyY333K..", ".....4SJ433yyyyyy4JJKK",
        "....IN4J4J4JY33yyQ34JK", "..I6J4J4J4JYyyyyQ33KK.",
        "..SJ433333YyyYY3333SK.", ".6J4J333333YY33333K.K.",
        "KKKJ4333YyY333333KN.K.", "KS8KKJ4JYyY33333KS.<KK",
        "K..TSKK43333333KN<.6JK", "K.WWW6TKK33333KS..-3K.",
        "K-WWWWW7SKK33KR.-#8K..", "4J8NWWWWWR7KKS..<1J...",
        "KK3I81WWWWWS1.+.N3K...", "..KKJ38NWWWWW.#6IK....",
        "....KK4J81WWW.S3K.....", "......KKJ4T6W1JK......",
        "........KK3IT4K.......", "..........KK3K........",
        "............K.........",
    )),
    "run": (32, 5, 6, (
        ".....8N6T6N8N6T6N8N661K", ".....1................K",
        ".....1.aBaaaaaaaWKWKK.K", ".....1.BBBcBcBBBKKKKK.K",
        ".....1................K", ".....1.WWWWWWWWWWWWWW.K",
        "2H2H22H2HKWWWWWWWWWWW.K", ".KKKKKKKKWWWtbbWWWGGW.K",
        "-RWW...1KWWWbb.WWfgbW.K", "#7WW...SKWWI.3IWWGGfW.K",
        ".M.1.K.1KWWWWWWWWWWWW.K", "..1.K.1KWWWW7R7WW1S1W.K",
        "...1W1KWWWWWWWWWWWWWW.K", "...8WSKWWWWWWWWWWWWWW.K",
        "..1.N.1K..............K", ".M.W<..1KKKKKKKKKKKKKKK",
        ".1WWK..1K..............", ".NWK.K.SK..............",
        "<KKKKKKKK..............", "Hr..rrrrrK.............",
        "KKKKKKKKKK.............",
    )),
    "logoff": (32, 5, 5, (
        "............1K.........", "..........1WWW.K.......",
        ".........1W.1KW.K......", "........1W.KGGKW.K.....",
        ".......1W.KK.g.KW.K....", "......1WW1rH6GKyKW.K...",
        "......SWWK2rHKyyyK.....", "......1WW.K3KbSLK.W....",
        "......SWWr.KbbKK.W.K...", "......1.rWb.KbK.W.K....",
        "......1..bW1.K.W.K.....", ".....KKKK.1.W.W.K......",
        "....LK1S1KK....K.......", "...LKS.yWYKKKKK........",
        "..YWK8yyyWL............", ".LWyKN..yyWYLYYLYYLYY..",
        ".YWyYKKKyyyWWWWWWWWWWK.", ".LWyYWWK.y.yyyyyyyyyy.K",
        ".YW..KK.y.y....y..y.y.K", ".L.y.y.y.y.KKKK.KK.K.K.",
        "..K.y.y.y.K....K..K.K..", "<..K.....K.............",
        "!...KKKKK..............",
    )),
    "shutdown": (32, 5, 5, (
        ".....111N..............", "...11....81............",
        "1WWWWW.......S1...11...", "NW....WW.......11...1..",
        "8W.K11..WW.......11..1.", "1W.KBB11..WW.......K1SK",
        "1W.KbbBaN1..WW...S1KS1K", "1W.KbbbbaBS1..W1S1SKS1K",
        "NW.KbbbtbbBB1..S1S1K1SK", "1W.KbtbtbbtbB..1SSSKSSK",
        "NW.KbbtWbtbba..S1S1KS1K", "8W.KbtbytbbbB..1S1SKS1K",
        "NW.Kbbbtbbbba..7S1SK1SK", "1W.aBbbtbtbbB.#M8N8KS1K",
        "71...BBbbbbba..8N8NK1SK", ".K11...aBbbbB.-R7R7K7K.",
        "..KK11...BBba#.7R7RKK..", "....KK11...BB.<N8N8K...",
        "......KK11...-.8N8NK...", "........KKN8#<#N8N8K...",
        "..........KK6N.8N8NK...", "............KK6N8KK....",
        "..............KKK......",
    )),
    "folder": (16, 1, 1, (
        "..11S1.........", ".1.y.y1........",
        "1.y.y..11S11S..", "1WWWWWWWWWWW1K.",
        "1Wy.y..y.y.yNK.", "SW.yN11N8N11S8K",
        "SW.y1NBaBaaaB1K", "1Wy.18BBBBcBBSK",
        "SW.yNWWWWWWWW.K", "1Wy.8WyHWWbWW.K",
        "8N81NWr2WGtbW.K", ".KKK8W2WWWGGW.K",
        "....NWWWWWWWW.K", "....8.........K",
        "....KKKKKKKKKKK",
    )),
    "terminal": (16, 1, 0, (
        "..1K..1KK..1K..", "...K.KSK.KKKSK.",
        "..11K.SK.1KKKK.", "..K.K.1KKKK.K..",
        "..KK1KSK.K.K1K.", "..KK.K1KK...KK.",
        "KrrrrK??KyyyKK.", "KrrrK??KyyyyyyK",
        "KrKK?3KKyBbKKK.", "KrK.?IK.KBbyyK.",
        "KrK.?KK.KBbKyyK", "KrKKKrKKyyKKyyK",
        "Krrrrr?KYyyyyYK", "K2222233KYYYYKK",
        "KKKKKKKKKKKKKK.",
    )),
    "home": (16, 1, 1, (
        "..N8N1........", ".My.y.1.......",
        "8y.y.yy1111S1.", "1WW.1NSWWWWWSK",
        "8W.1WtK1.y.y1K", "NW1WtW.K1.y.NK",
        "8WStWttKLy.y8K", "1W1Wt..KY.y.NK",
        "SWy1.tK8YY!y8K", "1W.y6KN.bbY.NK",
        "1Wy.y.8atbbL8K", "1S1NR7NSBtbbNK",
        ".KKKKKKKKatbbK", "..........BtbK",
        "...........KK.",
    )),
    "start": (16, 0, 1, (
        ".........KKKK...", ".......KKKKKKKK.",
        "K.....KKKrKKgKKK", "K.K.KKKKrrKKggKK",
        "..KKKKKKrrKKggKK", "r.....KKrKKKKgKK",
        "r.r.rrKKKKKKKKKK", "..rrrrKKKbKKyKKK",
        "b.....KKbbKKyyKK", "b.b.bbKKbbKKyyKK",
        "..bbbbKKbKKKKyKK", "K.....KKKKKKKKKK",
        "K.K.KKKKK....KKK", "..KKKKK........K",
    )),
    "show": (16, 0, 0, (
        "............;_..", "...........=:$..",
        "nnnni(((((=[%K(K", "nZni>WW}W={%KniK",
        "nni>WW}}=[%KAZiK", "ni>WW}9={%K(}AiK",
        "i>WW}9=[%K(}>>AK", "(WW}9W^%K(}>}(9K",
        "(W}9WWKWWK>}(>9K", "(}1WWWWWK(}>>(9K",
        "(}}FWWWK(}>>(>9K", "n}}}FWK(}>>(>(AK",
        "nn}}}K(}>>(>(AAK", "nZn}}>}>>(>(AZAK",
        "iiin9999999AAAAK", "KKKKKKKKKKKKKKKK",
    )),
    "web": (16, 0, 0, (
        "...........jjjj.", "......jjjjjj...j",
        "....jjDDDDEoj..D", "...zjV&jjEoEoj..",
        "..zxU.jjzzjp0oj.", "..xU{Djj..zE*0j.",
        ".z^]DDj....z0poj", ".1>OCDDDDEEooooj",
        "1>,CADjjjjjjjjjj", "1,DzADj.........",
        "~^CxAjD....zDDDi", "~CeBzADj..zDDDDi",
        "~z.wxzADjDDDDDi.", "1z..qqzAAjDDii..",
        ".zi..eqdzAii....", "..zzz...........",
    )),
    "mail": (16, 0, 0, (
        "......XZ00......", ".....XZ0DuX.....",
        "..v.DZ0D.Xu.....", "MMvvnZvMMMMMMMMK",
        "MWvnnv}}}}}}}}}K", "MWvDnB}}}}}}/)}K",
        "MWBBBBB}}}}})$}K", "MWWW}}}}}}}}}}}K",
        "MWW}}}}}}}}}}}}K", "MWW}}}}}}vDDDB}K",
        "MW}}}}}}}}v00B}K", "M}}}}}}}}}v00B}K",
        "MKKKKKKKKvZ0BBKK", ".....uX.vXZD.B..",
        ".....PuDXXD.....", "......uBvD......",
    )),
    "sound": (16, 0, 0, (
        ".......KK.......", "......YSKS......",
        ".....YyK........", "....YySS.WS...S.",
        "...YyWK.WWS..S..", ".YYyWyK.WWS.S...",
        "YW.WyWKKWWS.....", "Yy.yWyK.KWS.....",
        "Yy.WyWKSKWS.SSSS", "KYSyWyKKWWS.....",
        ".KKYyWK.WWS.....", "...KYyK.WWS.S...",
        "....KYSSWWS..S..", ".....KYK..S...S.",
        "......KYKS......", ".......KK.......",
    )),
    "keyboard": (16, 0, 0, (
        ".........SyK....", "..........KSK...",
        "............K...", "..SKSKSKSKSKS...",
        ".S..............", ".SSSSSSSSSSSSSS.",
        "SWWWWWWWWWWWWWSK", "SWSWKWKWKWKWKWSK",
        "SWSKKKKKKKKKKKSK", "SWSsWKWKWKWKWWsK",
        "SWSKKKKKKKKKKKSK", "SWSWKsWWWWsKWKSK",
        "SSSKKKKKKKKKKKSK", ".KKKKKKKKKKKKKK.",
    )),
    "clock": (16, 0, 0, (
        ".....SSSSSK.....", "...SSWWWWWSKK...",
        "..SWWSKKKSWWSK..", ".SWSSWWKWWSSWSK.",
        ".SWSWWWKWWWSWSK.", "SWSWWWWKWWWWSWSK",
        "SWSWWWWKWWWWSWSK", "SWKKWWWKWWWKKWSK",
        "SWSWWWWWKWWWSWSK", "SWSWWWWWWKWWSWSK",
        ".SWSWWWWWWKSWSK.", ".SWSSWWKWWSSWSK.",
        "..SWWSKKKSWWSK..", "...SSWWWWWSKK...",
        ".....SSSSSK.....",
    )),
    "notes": (16, 1, 0, (
        ".SSSSSSSSSSSSK", ".WyyyyyyyyyySK",
        ".WySySySySySyK", ".WSSSSSSSSSSSK",
        ".WWWWWWWWWWWSK", ".W.WWWWWWWWWSK",
        ".WWSSSSSSSWWSK", ".WWWWWWWWWWWSK",
        ".WWSSSSSSSWWSK", ".WWWWWWWWWWWSK",
        ".WWSSSSSSSWWSK", ".WWWWWWWWWWWSK",
        "SWWWWWWWWWWWSK", "WSSSSSSSSSSSSK",
        "SKKKKKKKKKKKK.", ".SSSSSSSSSSS..",
    )),
    "app": (16, 0, 1, (
        "WWWWWWWWWWWWWWWK", "WBBBBBBBBBBBBBSK",
        "WBWBBBBBBBWSWSBK", "WBBBBBBBBBBBBBSK",
        "WsssssssssssssSK", "WsSSSSSSSSSSSWsK",
        "WsSWWWWWWWWWWssK", "WsSWBBWWWrrWWssK",
        "WsSWBbWWWrrWWssK", "WsSWWWWWWWWWWssK",
        "WsSWWWWWWWWWWssK", "WsssssssssssssSK",
        "WSSSSSSSSSSSSSSK", "KKKKKKKKKKKKKKKK",
    )),
}


NETWORK_ICONS = ("rnaapp_110", "rnaapp_111", "rnaapp_112", "rnaapp_113", "rasapi32_110")


def network_icon(state):
    return NETWORK_ICONS[int(state.sending) + 2*int(state.receiving) if state.connected else 4]


@lru_cache(maxsize=48)
def _glyph(key):
    """Store each native-size pixel map in a transparent Cairo surface."""
    if key.startswith("panel:"):
        import explorer_icons
        return explorer_icons.panel_icon(key[6:],True)
    if key == "network":  # Start > Settings uses the idle pair.
        return _glyph(NETWORK_ICONS[0])
    if key in NETWORK_ICONS or key in ("rasapi32_104-0", "rasapi32_104-1", "mouse_ms"):
        return cairo.ImageSurface.create_from_png(str(Path(__file__).with_name(key + ".png")))
    if key == "notepad":
        import notepad_face
        tile = cairo.ImageSurface(cairo.FORMAT_ARGB32,16,16)
        notepad_face.icon(cairo.Context(tile),0,0)
        return tile
    if key in ("music", "pictures", "panels"):
        import icons
        return icons._surface(key)
    size, left, top, rows = _GLYPHS.get("sound" if key == "mute" else key, _GLYPHS["app"])
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    for y, row in enumerate(rows, top):
        for x, dot in enumerate(row, left):
            if dot != "." and (key != "mute" or x < 11):
                rect(ctx, x, y, 1, 1, _COLORS[dot])
    if key == "mute":
        for i in range(6):
            rect(ctx, 10+i, 5+i, 1, 2, 0xff0000)
            rect(ctx, 15-i, 5+i, 1, 2, 0xff0000)
    return surface


def icon(cr, key, x, y, size=16):
    """Paint a Start, menu, tray or task glyph with sharp integer edges."""
    if size <= 0:
        return
    if key == "programs" or key.startswith("program:"):
        import program_icons
        program_icons.draw(cr, key.removeprefix("program:"), x, y, size)
        return
    if key == "update":
        import update_icons
        update_icons.draw(cr,x,y,size)
        return
    if key == "monitors":
        import monitor_icons
        monitor_icons.draw(cr,x,y,size=size)
        return
    if key == "bluetooth":
        import bluetooth_icons
        bluetooth_icons.draw(cr,x,y,size)
        return
    if key in ("computer", "trash"):
        import explorer_icons
        explorer_icons.draw(cr, key, x, y, size)
        return
    tile = _glyph(key)
    zoom = size / tile.get_width()
    cr.save()
    cr.translate(x, y)
    cr.scale(zoom, zoom)
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


TRAY = ("language", "sound", "network", "bluetooth", "monitors", "updates")


def layout(width, count, language=False, show_clock=True, quick_launch=True, bluetooth=True,
           monitors=True, desktop_button=True, updates=False):
    """Return nonoverlapping button bounds for both drawing and hit tests.

    Reserve the Memphis desktop button separately from Quick Launch and the
    clock. Hide the less important shortcuts first on compact screens.
    """
    result = {"start": (2, 4, 54, 22)}
    # Pack the tray from the right, so a hidden clock leaves no empty slot.
    edge = width-2
    if desktop_button and width >= 82:
        result["show"] = (width-24, 4, 22, 22)
        edge -= 24
    if show_clock and edge >= 130:
        edge -= 61
        result["clock"] = (edge, 4, 61, 22)
    optional = {"language": language, "bluetooth": bluetooth, "monitors": monitors,
                "updates": updates}
    tray = (key for key in TRAY if optional.get(key, True))
    for index, key in enumerate(tray):
        size, minimum = (17, 77) if index else (18, 74)
        edge -= size
        if edge < minimum:
            break
        result[key] = (edge, 4, size, 22)
    right = min((x for k, (x, y, w, h) in result.items() if k != "start"),
                default=width+4) - 8
    left = 69
    reserve = min(120, max(24, count*16)) if count else 0
    for key in QUICK if quick_launch else ():
        if left + 37 + reserve > right:
            break
        result[key] = (left, 4, 22, 22)
        left += 23
    if left > 69:
        left += 15
    if count and right > left:
        # The three-shortcut desktop starts tasks at x=153. Each full-width
        # button is 160 pixels with a three-pixel gap before the next.
        stride = max(1, min(163, (right-left+3) // count))
        for index in range(min(count, right-left)):
            result[f"task:{index}"] = (left + stride*index, 4, max(1, stride-3), 22)
    return result


def _divider(cr, x, grip=False):
    rect(cr, x, 4, 1, 22, GRAY)
    rect(cr, x+1, 4, 1, 22, WHITE)
    if grip:
        rect(cr, x+4, 6, 3, 18, GRAY)
        rect(cr, x+4, 6, 2, 17, WHITE)
        rect(cr, x+5, 7, 1, 16, SILVER)


def _ink(cr, columns, x, y, white=False):
    for dx, bits in enumerate(columns):
        for dy in range(bits.bit_length()):
            if bits & (1 << dy):
                cr.rectangle(x+dx, y+dy, 1, 1)
    cr.set_source_rgb(white, white, white)
    cr.fill()


# Bitmap columns from the bold Start label in the supplied 640 x 480 screen.
_START = (
    0x8e, 0x19f, 0x111, 0x111, 0x1f3, 0xe2, 0, 0,
    0xfe, 0x1fe, 0x108, 0,
    0xc0, 0x1e8, 0x128, 0x128, 0x1f8, 0x1f0, 0,
    0x1f8, 0x1f8, 8, 0,
    0xfe, 0x1fe, 0x108,
)


def _clock(cr, value, x, y):
    # A 1 has the same advance as all other digits, despite its narrow ink.
    pos = x - (font.width(value) + 1) // 2
    for char in value:
        if char == "5":
            _ink(cr, (0x9f, 0x109, 0x109, 0x109, 0xf1), pos, y)
            pos += 6
        else:
            font.draw(cr, char, pos, y)
            pos += font._advance(char)


def app_icon(name):
    name = name.lower()
    if name in ("org.vapor98se.update", "windows update", "memphis update", "omarchy update"):
        return "update"
    if name == "org.vapor98se.updateauth":
        return "panel:passwords"
    if name == "org.vapor98se.monitors":
        return "monitors"
    if name == "org.vapor98se.bluetooth":
        return "bluetooth"
    if name == "org.vapor98se.system":
        return "panel:system"
    if name == "org.vapor98se.passwords":
        return "panel:passwords"
    if name == "org.vapor98se.panels":
        return "panel:panel"
    if name == "org.vapor98se.find":
        return "find"
    if name == "org.vapor98se.drives":
        return "panel:network"
    if name == "org.vapor98se.network":
        return "rasapi32_104-1"
    if name == "org.vapor98se.networksettings":
        return NETWORK_ICONS[0]
    if name in ("org.vapor98se.notepad", "notepad"):
        return "notepad"
    if name == "org.vapor98se.keyboard":
        return "keyboard"
    if name == "org.vapor98se.mouse":
        return "mouse_ms"
    if name == "org.vapor98se.taskbarproperties":
        return "settings"
    for key, classes in (
        ("terminal", ("foot", "terminal", "alacritty", "kitty", "ghostty", "wezterm")),
        ("home", ("folio", "nautilus", "dolphin", "thunar", "nemo", "files")),
        ("web", ("firefox", "chrom", "brave", "vivaldi", "librewolf", "zen-browser")),
        ("music", ("music", "mpv", "spotify", "vlc")),
        ("notes", ("texteditor", "plain", "gedit", "notepad", "mousepad", "kwrite", "code")),
        ("pictures", ("display", "loupe", "imv", "gimp")),
        ("settings", ("panels", "settings", "controlcenter")),
        ("sound", ("pavucontrol", "wiremix")),
        ("mail", ("mail", "thunderbird", "evolution")),
    ):
        if any(part in name for part in classes):
            return key
    return "app"


@lru_cache(maxsize=1)
def _checked():
    # Active task buttons use the shell's alternating white and face pixels.
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24, 2, 2)
    ctx = cairo.Context(tile)
    rect(ctx, 0, 0, 2, 2, SILVER)
    rect(ctx, 1, 0, 1, 1, WHITE)
    rect(ctx, 0, 1, 1, 1, WHITE)
    pattern = cairo.SurfacePattern(tile)
    pattern.set_extend(cairo.EXTEND_REPEAT)
    pattern.set_filter(cairo.FILTER_NEAREST)
    return pattern


def _task_text(cr, text, x, y, available, bold, color=BLACK, mnemonic=None):
    # Leave a column after bold glyphs. Overstriking the whole string would
    # join adjacent lowercase letters. Walk at most one button's worth of text.
    pen = 0
    letters = []
    for char in text:
        char = char if char.isprintable() else " "
        # The caption font keeps the hyphen at three pixels in both weights.
        extra = int(bold and char != "-")
        if pen + font.width(char) + extra > available:
            limit = available - font.width("...") - bold
            while letters and pen > limit:
                pen, _ = letters.pop()
            letters.append((pen, "..."))
            break
        letters.append((pen, char))
        pen += font._advance(char) + extra
    for index, (offset, glyph) in enumerate(letters):
        font.draw(cr, glyph, x+offset, y, color, 0 if index==mnemonic else None)
        if bold and glyph != "-":
            font.draw(cr, glyph, x+offset+1, y, color)


def _task(cr, bounds, task, selected, pushed):
    x, y, w, h = bounds
    if w < 6:
        rect(cr, x, y, w, h, BLACK if selected else GRAY)
        return
    down = selected or pushed
    bevel(cr, bounds, inset=down)
    if down:
        # The shell's pressed edge has black outside and gray inside,
        # the reverse of the sunken edit-control edge.
        for i, shade in enumerate((BLACK, GRAY)):
            rect(cr, x+i, y+i, w-2*i-1, 1, shade)
            rect(cr, x+i, y+i, 1, h-2*i-1, shade)
    if selected:
        rect(cr, x+2, y+2, w-4, 1, WHITE)
        cr.set_source(_checked())
        cr.rectangle(x+2, y+3, w-4, h-5)
        cr.fill()
    cr.save()
    cr.rectangle(x+2, y+2, w-4, h-4)
    cr.clip()
    name = task.get("class") or ""
    tx = x+4
    if name == "org.vapor98se.DellMusic":
        import explorer_icons
        explorer_icons.draw(cr, "cd", tx, y+3+int(down), 16)
    elif name == "org.vapor98se.Explorer":
        import explorer_icons
        glyph = {"My Computer":"computer", "Recycle Bin":"trash", "File System (/)":"drive"}
        explorer_icons.draw(cr, glyph.get(task.get("title"), "folder"), tx, y+3+int(down), 16)
    else:
        icon(cr, task.get("icon") or app_icon(name), tx, y+3+int(down), 16)
    room = x+w-4-(tx+19)
    if room >= 12:
        _task_text(cr, task.get("title") or name or "Application", tx+19,
                   y+6+int(down), room, bool(selected))
    cr.restore()


def language_badge(cr, code, x, y):
    """The same two-letter tile appears in the tray and the layout menu."""
    rect(cr, x, y, 16, 16, NAVY)
    code = code[:2].capitalize()
    if font.width(code) > 16:  # Condensed W for a wide pair.
        _ink(cr, (15, 496, 192, 48, 192, 496, 15), x, y+3, white=True)
        font.draw(cr, code[1], x+8, y+3, WHITE)
    else:
        font.draw(cr, code, x+(16-font.width(code))//2, y+3, WHITE)


@lru_cache(maxsize=1)
def _desktop_lamp():
    return cairo.ImageSurface.create_from_png(str(Path(__file__).with_name("desktop95-sm.png")))


def desktop_control(cr, x, y, pressed=False, checked=False):
    """22px Surface/Restore Desktop button from Memphis 4.10.1400."""
    down = pressed or checked
    if down:
        bevel(cr,(x,y,22,22),inset=True)
        for i,shade in enumerate((BLACK,GRAY)):
            rect(cr,x+i,y+i,21-2*i,1,shade)
            rect(cr,x+i,y+i,1,21-2*i,shade)
        if checked:
            cr.set_source(_checked())
            cr.rectangle(x+2,y+2,18,18)
            cr.fill()
    else:
        # The horizontal taskbar uses one gray column on the right but
        # both a gray and a black line under the button.
        rect(cr,x,y,22,22,BLACK)
        rect(cr,x,y,22,21,GRAY)
        rect(cr,x,y,22,1,WHITE)
        rect(cr,x,y+1,1,20,WHITE)
        rect(cr,x+1,y+1,20,19,LIGHT)
        rect(cr,x+2,y+2,19,18,SILVER)
    cr.set_source_surface(_desktop_lamp(),x+3+int(down),y+3+int(down))
    cr.paint()


def draw(cr, width, tasks, active, pressed, clock, muted, volume, desktop, language="",
         show_clock=True, quick_launch=True, network=NETWORK_ICONS[0], bluetooth="absent",
         monitors=True, desktop_button=True, updates=False):
    """Draw the Start button, shortcuts, current tasks and notification tray."""
    buttons = layout(width, len(tasks), language, show_clock, quick_launch, bluetooth is not None,
                     monitors, desktop_button, updates)
    rect(cr, 0, 0, width, HEIGHT, SILVER)
    rect(cr, 0, 0, width, 1, LIGHT)
    rect(cr, 0, 1, width, 1, WHITE)
    pushed = pressed == "start"
    bevel(cr, buttons["start"], inset=pushed)
    icon(cr, "start", 6+int(pushed), 7+int(pushed))
    _ink(cr, _START, 25+int(pushed), 10+int(pushed))
    if pushed:
        focus_rect(cr, (5, 7, 47, 15))
    if QUICK[0] in buttons:
        _divider(cr, 58, grip=True)
        last = 0
        for key in QUICK:
            if key not in buttons:
                break
            x,y,w,h = buttons[key]
            dot = pressed == key
            if dot:
                bevel(cr, buttons[key], inset=True)
            icon(cr, key, x+3+int(dot), y+3+int(dot))
            last = x+w
        _divider(cr, last+5, grip=True)
    for i, task in enumerate(tasks):
        key = f"task:{i}"
        if key in buttons:
            _task(cr, buttons[key], task, bool(active) and active == task.get("address"), pressed == key)
    if desktop_button and "show" in buttons:
        desktop_control(cr,*buttons["show"][:2],pressed=="show",desktop)
    tray = [buttons[key] for key in (*TRAY, "clock") if key in buttons]
    if tray:
        x = min(tray)[0] - 2
        _divider(cr, x-4)
        right = max(left+w for left,_,w,_ in tray)-1
        rect(cr, x, 4, right-x, 1, GRAY)
        rect(cr, x, 4, 1, 21, GRAY)
        rect(cr, right, 4, 1, 22, WHITE)
        rect(cr, x, 25, right-x+1, 1, WHITE)
        if "network" in buttons:
            icon(cr, network, buttons["network"][0]+1, 7)
        if "bluetooth" in buttons:
            import bluetooth_icons
            bluetooth_icons.draw(cr,buttons["bluetooth"][0]+1,7,state=bluetooth)
        if "monitors" in buttons:
            icon(cr,"monitors",buttons["monitors"][0]+1,7)
        if "updates" in buttons:
            icon(cr, "update", buttons["updates"][0]+1, 7)
        if "sound" in buttons:
            icon(cr, "mute" if muted else "sound", buttons["sound"][0]+1, 7)
        if "language" in buttons:
            language_badge(cr, language, buttons["language"][0]+1, 7)
        if "clock" in buttons:
            _clock(cr, clock, buttons["clock"][0]+30, 11)
