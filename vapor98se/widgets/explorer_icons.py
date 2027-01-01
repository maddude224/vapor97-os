"""Native Explorer glyphs for the desktop, toolbar, address bar and file list.

The shell and toolbar palettes follow the supplied Windows 98 SE references.
The file types use the same folded paper outline with individual emblems.
Each grid encodes a square at its original size. The palette starts with a,
and dots leave the background transparent.
"""
from array import array
from functools import lru_cache
from pathlib import Path
from string import ascii_letters, digits

import cairo


_INDEX = ascii_letters + digits
_GLYPHS = {
    "back_disabled": (
        "808080 ffffff",
        (
            "....................", "....................", "....................",
            "....................", "........a...........", ".......aab..........",
            "......aaab..........", ".....aaaab..........", "....aaaaaaaaaaaaa...",
            "...aaaaaaaaaaaaaab..", "..aaaaaaaaaaaaaaab..", "...aaaaaaaaaaaaaab..",
            "....aaaaaaaaaaaaab..", ".....aaaabbbbbbbbb..", "......aaab..........",
            ".......aab..........", "........ab..........", ".........b..........",
            "....................", "....................",
        ),
    ),
    "forward_disabled": (
        "808080 ffffff",
        (
            "....................", "....................", "....................",
            "....................", "...........a........", "...........aa.......",
            "...........aaa......", "...........aaaa.....", "...aaaaaaaaaaaaa....",
            "...aaaaaaaaaaaaaa...", "...aaaaaaaaaaaaaaa..", "...aaaaaaaaaaaaaabb.",
            "...aaaaaaaaaaaaabb..", "....bbbbbbbaaaabb...", "...........aaabb....",
            "...........aabb.....", "...........abb......", "............b.......",
            "....................", "....................",
        ),
    ),
    "up": (
        "868686 cccccc ffffff b2b2b2 040404 dddddd 4d4d4d f1f1f1 e3e3e3",
        (
            "....................", "....................", "...aaaaaaa..........",
            "..accccccbe.........", ".aciibbbbdde........", "aaaaaaaaaaaaaaaaaaae",
            "acccccccccccccccccce", "acccchhhhhfffbbbddae", "acchhhghhfffbbbdddae",
            "acchigggfffbbbbddade", "achhgggggfbbbdddadae", "achhhfgffbbbdddadaae",
            "achhffgfbbbbddadadae", "achfffgbbbbddadadaae", "acffbbgbbdddadadaaae",
            "acffbbgggggggggaaaae", "acffbbbbddadadaaaaae", "acbbbbbddadadaaaaaae",
            "eeeeeeeeeeeeeeeeeeee", "....................",
        ),
    ),
    "cut": (
        "868686 040404 cccccc ffffff b2b2b2 5f5f5f dddddd",
        (
            "....ab........aa....", "...aeb........adb...", "...adab......adab...",
            "....acb......acb....", "....adab....adab....", ".....acb....acb.....",
            ".....adab..adab.....", "......acb..acb......", "......adabadab......",
            ".......acbacb.......", ".......adabab.......", "........acbb........",
            "........aceb........", ".....aaacebaaaaa....", "....adgcab.acdccb...",
            "...adbbfeb.adbbfab..", "...agb.feb.agb.feb..", "...acfffab.acfffab..",
            "....beeab...beeab...", ".....bbb.....bbb....",
        ),
    ),
    "copy": (
        "ffffff 868686 040404 dddddd cccccc f1f1f1 666666 333333 e3e3e3",
        (
            "bbbbbbbbbb..........", "baaaaaaaabc.........", "baaaaaaaabec........",
            "baaaaaaaabaec.......", "baahhhbbbbbbbbbb....", "baaaaabaaaaaaaabc...",
            "baahhhbaaaafffibec..", "baaaaabaaafffiibaec.", "baahhhbaabbbbidccccc",
            "baaaaabaffiiddddddec", "baahhhbafbbbbbbbbdec", "baaaaabafifffffdddec",
            "baahhhbafbbbbbbbbdec", "baaaaabaffffddddddec", "beeeeebafggggggggdec",
            "ccccccbfffddddddddec", "......bffggggggggdec", "......bdddddddddddec",
            "......beeeeeeeeeeeec", "......cccccccccccccc",
        ),
    ),
    "paste": (
        "040404 868686 ffffff b2b2b2 cccccc 666666 dddddd f1f1f1 e3e3e3 777777 333333",
        (
            "....................", ".....bbbbbb.........", ".bbbbfceedajjjj.....",
            "bcccfcdkkdbaddda....", "bcifciiiddbbadda....", "bciaaaaaaaaaadda....",
            "biihhhggeeedddda....", "bihhhgggeeddddda....", "bihhgggeedddddda....",
            "bihgggeebbbbbbbb....", "bhhggeeebccccccba...", "bhggeeddbccccccbca..",
            "bgggeeddbcfffccjaaa.", "bggeedddbccccccceea.", "bdddddddbcfffffffea.",
            ".aaaaaaabccccccccea.", "........bcfffffffea.", "........beeeeeeeeea.",
            "........aaaaaaaaaaa.", "....................",
        ),
    ),
    "undo": (
        "040404 b2b2b2 868686 cccccc e3e3e3 ffffff",
        (
            "....................", "....................", "....................",
            "...........ccccc....", ".........cceeeeda...", ".c.....ccedbbbbeba..",
            ".ca...cedbbaaaabdba.", ".cfa.cfdbaa....cdba.", ".cffafdba......cdba.",
            ".cffedba.......cdba.", ".cfedba........cdba.", ".cedddba.......cdba.",
            ".cbbbbbba.....cdba..", ".aaaaaaaaa....cdba..", ".............cdba...",
            ".............cdba...", ".............aaa....", "....................",
            "....................", "....................",
        ),
    ),
    "delete": (
        "868686 0c0c0c cccccc ffffff 4d4d4d",
        (
            "....................", ".aaaa...............", ".adcab...........e..",
            "..adcab........ab...", "...aacab......ab....", ".....aaab....ab.....",
            ".......aab..ab......", "........aabab.......", ".........aab........",
            "........aabab.......", ".......aab..ab......", "......aab....ab.....",
            ".....acb......ab....", "....adab.......ab...", "...adcb.........a...",
            "..adcab..........e..", "..acab..............", "..aab.............e.",
            "...b................", "....................",
        ),
    ),
    "properties": (
        "ffffff cccccc 868686 dddddd 040404 666666 e3e3e3 5f5f5f 333333 b2b2b2",
        (
            "....................", "..........cccccc.cc.", ".........caaddddcaa.",
            "........cdiddbbbjdd.", ".cccccccdibcbbbccjj.", ".caaaacdibcbccccecc.",
            ".caaacdibibcbeeeeee.", ".caaaiibabibebbbe...", ".caaabbaaabebbdbe...",
            ".caaaaaaaaaadddbe...", ".caaffafffffffdbe...", ".caaaaaaaaagggdbe...",
            ".caaffafffffffdbe...", ".caaaaagggggggdbe...", ".caaffdfffffffdbe...",
            ".caaggggggggggdbe...", ".caghhdhhhhhhhdbe...", ".caddddddddddddbe...",
            ".cbbbbbbbbbbbbbbe...", ".eeeeeeeeeeeeeeee...",
        ),
    ),
    "views": (
        "ffffff 040404 868686 cccccc 5f5f5f 666666 a0a0a4 dddddd",
        (
            "....................", "....................", "cccccccccccccccccccb",
            "chgggggggggggggggggb", "ceeeeeeeeeeeeeeeeeeb", "caaaaaaaaaaaaaaaaadb",
            "caaffaaaaaaffaaaaadb", "caafababbbafababbbdb", "caabbbaaaaabbbaaaadb",
            "caaaaaaaaaaaaaaaaadb", "caaffaaaaaaffaaaaadb", "caafababbbafababbbdb",
            "caabbbaaaaabbbaaaadb", "caaaaaaaaaaaaaaaaadb", "caaffaaaaaaffaaaaadb",
            "caafababbbafababbbdb", "caabbbaaaaabbbaaaadb", "cddddddddddddddddddb",
            "bbbbbbbbbbbbbbbbbbbb", "....................",
        ),
    ),
    "back": (
        "c0c0c0 000000 ffffff",
        (
            "....................", "....................", "....................",
            "....................", "........b...........", ".......cb...........",
            "......cab...........", ".....caab...........", "....caaaacccccccb...",
            "...caaaaaaaaaaaab...", "..baaaaaaaaaaaaab...", "...baaaaaaaaaaaab...",
            "....baaaabbbbbbbb...", ".....baab...........", "......bab...........",
            ".......bb...........", "........b...........", "....................",
            "....................", "....................",
        ),
    ),
    "forward": (
        "c0c0c0 000000 ffffff",
        (
            "....................", "....................", "....................",
            "....................", "...........b........", "...........cb.......",
            "...........cab......", "...........caab.....", "...ccccccccaaaab....",
            "...caaaaaaaaaaaab...", "...caaaaaaaaaaaaab..", "...caaaaaaaaaaaab...",
            "...bbbbbbbbaaaab....", "...........caab.....", "...........cab......",
            "...........cb.......", "...........b........", "....................",
            "....................", "....................",
        ),
    ),
    "flag": (
        "000000 333300 330000 111111 003300 1c1c1c 003333 663333 292929 000033 666633 "
        "336633 333333 333366 663300 424242 336666 336699 669999 5f5f5f 996666 cc9900 "
        "4d4d4d 669966 cc6633 336600 cc6666 cc9966 393939 666699 222222 669933 339933 "
        "996633 993333 777777 666666 cc9999 555555 ffcc00 9999cc 6699cc ff3333 993300 "
        "66cc66 cc6600 cc3333 666600 3366cc 003366",
        (
            "aaaaaaaaaaaaaaaaaaaa", "aaaaaaaaaaaaaaaaaaaa", "aaaaaaaaaaacaeedeaaa",
            "aaaaaaaaaccbEbgbebaa", "aacacaaccohkktFlleba", "acbcbchohtpfadikGmea",
            "cciwhhHwficbbliaxmea", "aboIJKKJEyQRgSGatzfe", "acchABBAjyTIzxFaxlfa",
            "achHuALBdyUofllaMeea", "afmpuuLuiCdjbVbakbda", "afCtqpppfqrqoNvakbaa",
            "ajirDsOsarWqoNvabdaa", "agnqDsOsirrnzvvakdca", "adgnrPPsfndaaaaahbaa",
            "aagmnlMiapmCmbbfkbaa", "ajagmnnDqwXdbdddcbda", "aaajjggjgjdaaaaaaaaa",
            "aaaaaadaaaaaaaaaaaaa", "aaaaaaaaaaaaaaaaaaaa",
        ),
    ),
    "folder": (
        "ffff9f ffcf9f cfcf60 9f9f00 efefef 303000 000000 fff7ef",
        (
            "................................", "................................",
            "................................", "....dddddddddg..................",
            "...deaaaaaaaadg.................", "..deaaaaaaaaaadg................",
            ".dhaaaaaaaaaaaadg...............", "dcccccccccccccccdddddddddddddd..",
            "deeeeeeeeeeeeeeeeeeeeeeeeeeeeeg.", "deaaaaaaaaaaaaaaaaaaabaabaaabacg",
            "deaaaaaaaaaaaaabababaaabaaababcf", "deaaaaaaaaaaaaaaaaaaaabaabbaaacf",
            "deaaaaaaaaaaaaaaaababaaabaaaabcf", "deaaaaaaaaaabababaaaaaaaabababcf",
            "deaaaaaaaaaaaaaaaababababaaabacf", "deaaaaaaaabaaaabaaaaaaabaabbabcf",
            "deaaaaaaaaaaabaababaabaabaaabacf", "deaaaaaabaaaaaaaaaaababaabbaabcf",
            "deaaaaaaaababababbabaaaabaabbacf", "deaaaabaaaaaaaaaaaaababbabbbabcf",
            "deaaaaaabaaababababaabaabaabbbcf", "deaaaaaaaaabaaaaababbabbabbabacf",
            "deababaababaababaaaaabbbbabbbbcf", "deaaaaaaaaabaababbabbaaabbbbabcf",
            "deaababaabaaababaabaabbbabaabbcf", "debaaaaabaabbaababaabbbabbbbbbcf",
            "deaaababaabaabbababbaabbbabbbbcf", "debababaababaaababaabbababbbabcf",
            "dccccccccccccccccccccccccccccccf", ".ffffffffffffffffffffffffffffff.",
            "................................", "................................",
        ),
    ),
    "floppy": (
        "808080 000000 ffffff cfcfcf 909090 b0b0b0 9fffff cfcf9f 707070 cfffff dfdfdf "
        "e0e0e0 d0d0d0 009f9f fffff0 c0c0c0 a0a0a0 9f3000 ff0000 800000 f0f0f0",
        (
            "................................", "................................",
            "................................", ".................aaaaaaaaaaaaaa.",
            "................acfnnnnnnnnnnpab", "................acpggggggggggbab",
            "................acfjjjjjjjjjjpab", "................acpcjcjcjcjcjfab",
            "................acfggggggggggpab", "................acpccccccccccfab",
            "................acfggggggggggeab", "................acpfjcjcjcjceiab",
            "................acfefefefefeieab", "................acefedddddaieiab",
            "...aiiiiiiiiiiiiacfifdbddqbiceab", "..aaaaaaaaaaaaaaacifidbdddbeciab",
            ".aeeeeeeeeeeeeeeacfifqdqdqbiceab", "acccccccccccccccaaaaabbbbbbaaaab",
            "aclololcldkdkdmdmbbbbbbbbbbbbbb.", "acolokckklkkdmdmdmdddsrfdheaib..",
            "aclolcklkkkdkdmdmdmdfrtdfheaib..", "acokolckmaaaaaaaamdfdfdfdheaib..",
            "aclaaaaaabbbbbbbbaaaaaadfheaib..", "acoccccccbbbbbbbbccccccfdheaib..",
            "aclolkudkccccccccmfdfdfdfheaib..", "achhhhhhhhhhhhhhhhhhhhhhhheab...",
            "aaaaaaaaaaaaaaaaaaaaaaaaaaeb....", ".bbbbbbbbbbbbbbbbbbbbbbbbbb.....",
            "................................", "................................",
            "................................", "................................",
        ),
    ),
    "drive": (
        "707070 ffffff a0a0a0 b0b0b0 000000 808080 909090 9f9f9f c0c0c0 cfcfcf 5f5f5f "
        "d0d0d0 dfdfdf 008000 00ff00 606060 e0e0e0 306000",
        (
            "................................", "................................",
            "................................", "................................",
            "................................", "................................",
            "................................", "................................",
            "................................", "................................",
            "................................", "................................",
            "................................", "................................",
            "................................", "....aaaaaaaaaaaaaaaaaaaaaaaaaa..",
            "...agggggggggggggggggggggggggpe.", "..fdddddddddddddddddddddddddake.",
            ".fbbbbbbbbbbbbbbbbbbbbbbbbbhake.", ".fbqmllljjjiiidddddcccoonhchake.",
            ".fbmlljjjjiiididdcddccnnrgchake.", ".fbmllljjjiiiidddddcccchhhchake.",
            ".fbmaaaaaaaaaaaaaaaaaaaaagchake.", ".fbmbbbbbbbbbbbbbbbbbbbbbhchake.",
            ".fbmaaaaaaaaaaaaaaaaaaaaagchake.", ".fbmbbbbbbbbbbbbbbbbbbbbbgchake.",
            ".fbcccccccccccccccccccccccchae..", ".ffffffffffffffffffffffffffae...",
            "..eeeeeeeeeeeeeeeeeeeeeeeeee....", "................................",
            "................................", "................................",
        ),
    ),
    "cd": (
        "b0b0b0 000000 ffffff a0a0a0 808080 707070 c0c0c0 e0e0e0 303030 cfcf60 dfdfdf "
        "30cfcf 9f9f9f 9fffcf ffff9f cfcfcf cfff9f 609f9f cfcf9f 909090 309fcf cfffcf "
        "60cf9f d0d0d0 5f5f5f 009f9f efefef 009fcf 9fcf9f f0f0f0 ffffcf 606060 60cfcf "
        "00ff00 008000 30cf9f 00cfcf 309f9f 006060 cfcf30 609f60 006000",
        (
            ".............eeeeeeeeeb.........", "...........eeqoEojjjjaabb.......",
            "..........ewwqqoojjjjaagdb......", ".........erwwqqqojjjjaadaxb.....",
            "........errrwwqqojjjaaadaacb....", ".......euurrwJqqoojjaadggckhb...",
            "......elluurrrCqoojjaadgckggdb..", "......ellluurrCqqojaadgcxaaadb..",
            ".....ennllluurrCqojjadcpaaadmdb.", ".....ehhnnlluurCqojadcpaadmtetb.",
            "....egkhhhnnluuryiiiymaddmeeffdb", "....eghkhhhhnnuyiccciyddteeeefdb",
            "....eggkgkaghhficccccieaaadaaapb", "....emmmmmammhFiccccciFxakakahDb",
            "....eagagagapaficccccieakkkhhhcb", "....epccDAhxpgayiccciyghkkhhhAAb",
            "....epcDhxpggaaeyiiiynnkkhhhhcAb", ".....eckxpgaadmgaeFflznnhhhAAcb.",
            "...ffegkgaaamdagsjovlKznnnAAckb.", "..feeetgaadmdaggpsovllBGnnnDcb..",
            ".fmmmmtdadmmaggpssovvGBzznnnkb..", "fccccccemttaggggssoEvllzzzGnb...",
            "fckxpppgeeaaaaggsssovwlBzBzib...", "fckccccccedggggpgsjovlllBLifb...",
            "fckeeeeeeeeedpgpsssoEvllMiftb...", "fcxbbbbbbbbbedaxssNovvwiiaatb...",
            "fckccccccccccffyiiiiiiifdgatb...", "fckHHIpggaaaaddffffffffedgatb...",
            "fckOIPggggaaaaddddmmtteedgatb...", "fcdddddddddddddddddddddddgab....",
            "fffffffffffffffffffffffffgb.....", ".bbbbbbbbbbbbbbbbbbbbbbbbb......",
        ),
    ),
    "printers": (
        "ffff9f 808000 ffcf9f ffffff 808080 300000 000000 cfcf60 707070 c0c0c0 cfcfcf "
        "dfdfdf d0d0d0 f0f0f0 b0b0b0 e0e0e0 30ff60 309f30 ff0000 800000",
        (
            "................................", "................................",
            "....bbbbbbbbbg..................", "...bdaaaaaaaahg.................",
            "..bdaaaaaaaaaahg................", ".bdaaaaaaaaaaaahg...............",
            "bhhhhhhhhhhhhhhhhbbbbbbbbbbbbb..", "bdddddddddddddddddddddddddddddg.",
            "bdaaaaaaaaaaaaaaaaaaacaacaaacabg", "bdaaaaaaaaaaaaacaceeehacaaacacbf",
            "bdaaaaaaaaaaaaaahemndeehaccaaabf", "bdaaaaaaaaaaaaheempnnddggaaaacbf",
            "bdaaaaaaaaaaheieoopnnnghhcacacbf", "bdaaaaaaaaheedjeiioomghhcaaacabf",
            "bdaaaaaaheidkkkjjjiigjeehaccacbf", "bdaaaaaeedllqrkkjjjjgjjoegaacabf",
            "bdaaaaaedddlllstkkjjjjieegcaacbf", "bdaaaaaedmmddllllkkkeeeiegaccabf",
            "bdaaaacedmmmkddllkeiieieigccacbf", "bdaaaaaiijmkmkjdieieeieeggacccbf",
            "bdaaaaaheiijkjkjeieeieggghcacabf", "bdacacaagjjiijjjeeieggeighccccbf",
            "bdaaaaaahggjjiioeiggeigghcccacbf", "bdaacacaachggjjiggeigghcacaaccbf",
            "bdcaaaaacaachggjiegghccaccccccbf", "bdaaacacaacaahhggghcaacccaccccbf",
            "bdcacacaacacaaacacaaccacacccacbf", "bhbbbbbbbbbbbbbbbbbbbbbbbbbbbbbf",
            ".ffffffffffffffffffffffffffffff.", "................................",
            "................................", "................................",
        ),
    ),
    "settings": (
        "ffff9f ffcf9f 808000 ffffff cfcf60 000000 300000 808080 a0a0a0 000060 800000 "
        "cfcfcf c0c0c0 d0d0d0 e0e0e0 707070 a0cff0 ff9f9f ff0000 b0b0b0 3060cf 609fcf",
        (
            "................................", "................................",
            "....cccccccccf..................", "...cdaaaaaaaaef.................",
            "..cdaaaaaaaaaaef................", ".cdaaaaaaaaaaaaef...............",
            "ceeeeeeeeeeeeeeeeccccccccccccc..", "cdddddddddddddddddddddddddddddf.",
            "cdaaaaaaaaaaaaaaaaaaabaabaaabacf", "cdaaaaaaaaaaaaababhhhhfeaaababcg",
            "cdaaaaaaaaaaaaaaaahdoifeabbaaacg", "cdaaaaaaaaaaeeeeeaholifebaaaabcg",
            "cdaaaaehheehhhhhhhpolifeabababcg", "cdaaaahddhpdddddddfolifebaaabacg",
            "cdaaaahdnddnnnnnmmdfifebaabbabcg", "cdaaaahnthhimmmmihidffeabaaabacg",
            "cdaaaahphffhimipfffiffeaabbaabcg", "cdaaaaeffebfflffeeefffeabaabbacg",
            "cdaaaabaaaaaflfeaaehtfebabbbabcg", "cdaaaaaabaaafmfebabhlfeabaabbbcg",
            "cdaaaaaaaaabflfeabahlfebabbabacg", "cdababaababajjjeaaekkkebbabbbbcg",
            "cdaaaaaaaaajdqufebkdrsfebbbbabcg", "cdaababaabajqvjfeakrskfeabaabbcg",
            "cdbaaaaabaajqvjfebkrskfebbbbbbcg", "cdaaababaabjqujfeakrskfebabbbbcg",
            "cdbababaababaaababaabbababbbabcg", "cecccccccccccccccccccccccccccccg",
            ".gggggggggggggggggggggggggggggg.", "................................",
            "................................", "................................",
        ),
    ),
    "computer": (
        "606060 e0e0d0 9f9f9f c0c0c0 000000 808080 003030 efefef 1f1f1f 30309f ffffff "
        "008080 afaf90 006060 505050 e0e0e0 009f9f cfcfcf cfcfff 9f9fcf fffff0 00309f "
        "202020 5f5f5f 909090 30cfcf 9fcfff cf9fff 30ff60 008000 b0b0b0",
        (
            ".........cccccccccccccccccccc...", "........cbddddddddddddddddddfe..",
            ".......ckkkkkkkkkkhhhhhhhhdfae..", "......ckhhbbhbbhbbhbbhbbhbfaae..",
            "......cubgggggggggggggggbdfaae..", "......ckbgqqqqlqllnlnnnnhdfaae..",
            "......ckbgqzqjjjjjjjjjlnbdfaae..", "......ckbgqqqjAssssssvlnbdfaae..",
            "......ckpgqjjjjjjjjvsvlnbdfaae..", "......cuhgqjtttttttvBilnbdfaae..",
            "......ckbgqjbkkkkbbisilnbdfaae..", "......ckbgqjbkkkbbriiilnbdfaae..",
            "......ckpgqjbbbbbrrillnnbdfaae..", "......cuhgqjjjjiiiiilnlnbdfaae..",
            "......cubgllllllllllnlnnbdfaae..", "......cubgggggggggggggggbdfaae..",
            "......cuhpbppppppppppppppdfaae..", "......cbddddddddddddddddddfaaea.",
            "......caxoooooxoooooooooooooeacw", ".......eeeeeeeeeeeeeeeeeeeeeacai",
            ".....caaaaaaaaaaaaaaaaaaaaaacaai", ".....chbbbbbbbrrrrmmmmyyccffaaai",
            ".....cbCDbbrrdddmmmmwwiiwfffaaai", ".....cbbrrddmmmmmmcccccccfffaaai",
            "....ffffffffffffffffffffffffaaai", "...cEbbbbhbbbbbhbbbbbhbbbbhcaai.",
            "...chdebdebdebmebcebcebcebcaai..", "..chdehdebdehmebmehcebcehdaai...",
            ".cbdeddeddeddeddedcedcecbcai....", "chbbbbbbbbbbbbbrrrrdddmmcai.....",
            "ccccccccccccccccccccccccai......", "caaaaaaaaaaaaaaaaaaaaaaai.......",
        ),
    ),
    "trash": (
        "e0e0d0 c0c0c0 cfcfcf 606060 ffffff 9f9f9f 1f1f1f 707070 505050 2f2f2f 008000 "
        "4f4f4f afaf90 006000 5f5f5f 808080 9fcf9f 609f60 efefef 202020 d0d0d0",
        (
            ".......fffffff..................", "....fffgggdhffdd................",
            ".fffggggggjdhffbddd.............", "ftgggggggggjohffbbmddd..........",
            "feeeggggggggjohffbbmbmddd.......", "fbbbeeeggggggjdhffbbmbmbmddd....",
            "fsaabbbeeeggggtdhffbbmbmbmbbdd..", "faaaaasbbbeeeggjohffbbmbmbbeei..",
            "faaaaaaaacbbbeeejdhffbbmbeeddl..", "fcaaaaaaaacacbbbeeehffbeehddii..",
            ".maaaaaaacacaccbbbbeeeehhddoil..", ".faaaqaqkkkrecccbcbbbhhhhddil...",
            ".faaakqeaankrekscbbbbhhhddoii...", ".faakkkesaankrkebcbbbhhhddiil...",
            ".fakkkkkeaacnkkecbbbmhhddoill...", ".fcaakknneannnkebcbbhhhddilj....",
            "..maakneaacaqrnecbbbhhddoilj....", "..faarnescacacccbcbbhhdoiilj....",
            "..faaqneaacacccbcbbmhddoillj....", "..faaqnqacaraccnebbhhddiilj.....",
            "..fcaaqneackccqnebbhddoillj.....", "...maaaqnerkccrnebbhddilljj.....",
            "...faaaasrkkrkknebmddoillj......", "...faaaaeqrkkknecchddiiljj......",
            "...pcaaassernqecccddoilljj......", "....pmaacaceqneuccddiiljjj......",
            ".....ppmacacscacccdoilljj.......", ".......ppmcacacccmoiiljjj.......",
            ".........ppmacaccdoilljtj.......", "...........ppmcccoiiljj.........",
            ".............ppmcoili...........", "...............ppio.............",
        ),
    ),
    "documents": (
        "ffff9f ffcf9f fffff0 9f9f00 303000 c0c0c0 808000 e0e0d0 cfcf60 00309f 808080 "
        "a0a0a0 4f4f4f 003030 000000 505050 afaf90 cfcf30 202020 0f0f0f",
        (
            "................................", "................k...............",
            "...............kqp..............", "..............kccfp.............",
            ".............kccccfm............", ".....gggggggkccccccfm...........",
            "....gaaaaaikccccccccfm..........", "...gaaiiidkccccjcccccfp.........",
            "...gaiiidkccccjlccccccfmgggg....", "...gaiidkccccjlhjccccccqmiign...",
            "...gardkccccjlhjlcjcccccfsiign..", "...gadkhhhhjlhjlhjlhjhhhhfmign..",
            "...gakffffjlfjlfjlfjlffffhfmgn..", ".ddddddddddddddddddddddddfhfmn..",
            "dcccccccccccccccccccccccadfhfo..", "dcaaaaaaaaabaabababaaabaaidfhfo.",
            "dcaaaaaaaaaaaaaaaaaaabaabadfhhft", "dcaaabaaabaabaaaababaaabaadfhfo.",
            "dcaaaaaaaabaababaaaaaaaabaidfo..", ".dcaaaababaaaaaaaaababaaaabdoe..",
            ".dcabaaaaaababaababbabababbdee..", ".dcaaaababaaaaababaababababiee..",
            ".dcaaabaaaababaabbabaabababbee..", "..dcabababaababaaababbabababee..",
            "..dcaaaaaabaabaabbabaababbbbde..", "..dcbaaabaaababbaababbabababde..",
            "..dcababaabbaabaabbababbbabbde..", "...daabaabaabbabbaababababbbde..",
            "...dbbbbbbbbbbbbbbbbbbbbbbbbde..", "...dddddddddddddddddddddddddde..",
            "....eeeeeeeeeeeeeeeeeeeeeeeee...", "................................",
        ),
    ),
    "network": (
        "9f9f9f 1f1f1f e0e0d0 c0c0c0 ffffff 606060 cfcfcf 3030cf 003060 008080 efefef "
        "309f9f 306060 afaf90 808080 0060cf 30009f 603000 ff9f00 0060ff 609fff 30cfcf "
        "309f30 5f5f5f 202020 30ff60 006030 ffcf9f 00ffff fffff0 f0f0f0 ffff00",
        (
            "..aaaaaaaaaaaaaaaa..............", ".adddddddddddddddoy.............",
            "aeeeeeeeeeeeeeegaob.............", "aekkkckckckckckdaob.............",
            "aeciiiiiiiiiiicdaob.............", "aecihppphhhhhqcdaob.............",
            "aekiptutphhhhqcdaob.............", "aecipueuphhhhqcdaob.............",
            "aeciptutphhhhqcdaob.............", "aecihppphhhhhaaaaaaaaaaaaaaaa...",
            "aecihhhhhhhhadddddddddddddddoy..", "aecihhhhhhhaeeeeeeeeeeeeeegaob..",
            "aeciqqqqqqqaekckckckckckckdaob..", "aecccccccccaeciiiiiiiiiiicdaob..",
            "accccgggdddaecijllljljjmmcdaob..", ".bbbbbbbbbbaecillvlljljjmkdaob..",
            "fffffffffffaecilvCvlljjmmcdaob..", "aeeeeeekkkcaDkillvlljljjmcdaob..",
            "aeggggggggnaecijllljljjmmkdaob..", "aegzwggddddaekiljljljjmjmcdaob..",
            "aegwAddddnaaekijljljjmjmmcnaob..", "acdddddnnaaaecimmmmmmmmmmcnaobf.",
            ".bbbbbbbbbbaeccccccEkcckccnabfay", "......afbjjaccccgggddddnnnnbfafb",
            "......afbjjjbbbbbbbbbbbbbbbfaffb", "......axbjjffffffffffffffffafffb",
            "......axbjjaeeeecccckcccccccfffb", "aaaasssrbaaaeggggggggggnnnaafffb",
            "ffffsFBrbxxaegzwgggggddbbbaafffb", "bbbbsBsrbbbacgwAggggddneecaaffb.",
            "....rrrrb..acdddddnnnnnnnaaafb..", "............bbbbbbbbbbbbbbbbb...",
        ),
    ),
    "archive": (
        "9f9f60 606030 000000 cfcf9f 808000 808080 afaf90 707070 b0b0b0 f0f0f0 cf9f60 "
        "e0e0e0 c0c0c0 ffffff 008080 404040 303000 4f4f4f 303030 fffff0 efefef 0f0f0f "
        "3f3f3f",
        (
            "................................", "................................",
            "................................", "............aaaaaaaa............",
            "...........addddddabc...........", "..........adaccccccabc..........",
            "..........ahroooooocbc..........", "....aaaaaahmcaaaaaacbcaaaaaaaa..",
            "...adiiiihnnmciiiiicbciiiiiiiic.", "..bbbbbbhthnnmcbhbbcbbbbbbbbaiec",
            ".bdddddhjhjcjjmhmcdddddddddebaac", "bdagaghnhjjjcuhjjmvbagagagadebac",
            "bdgaghnhjjjjjhjjjjmcbagagagabaac", "bdaghnhlllllhlllllllcbaaaaafbaec",
            "bdgeeeeeeeeeeeeeeeeeeeeeeafabaec", "bdaeddddddddddddddddddddeaafbeec",
            "bdgedakakagakagakakaaaadeafabeec", "bdagakagagagakakagaaaaaaaaafbebc",
            "bdkagagaaaaaaaaaaaaaaaaaaafabbbc", "bdakagaaaaaaaaaaaaaaaaaaaaafbbbc",
            "bdkakaaaaaaaaaaaaaaaaaaaaafabbpc", "bdakaaaaaaaaaaaaaaaaaaaaaaafbbrc",
            "bdkagaaaaaaaaaaaaaaaaaaaaafabppc", "bdagaaaaaaaaaaaaaaaaaaaaaaafbpqc",
            "bdgagaaaaaaaaaaaaaaaaaaaaafabqwc", "bdagafafafafafafafafafafafafbqsc",
            "bdgafafafafafafafafafafafafabsc.", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbqc..",
            ".cccccccccccccccccccccccccccc...", "................................",
            "................................", "................................",
        ),
    ),
    "computer16": (
        "606060 9f9f9f e0e0d0 c0c0c0 1f1f1f ffffff 003030 202020 808080 afaf90 006060 "
        "efefef 009f9f 6060ff cfcfff 008080 60cf9f 2f2f2f fffff0 3030ff 609fcf 609f9f "
        "9f60cf f0f0f0",
        (
            "....bbbbbbbbbbb.", "...bddddddddddbr", "...bffffffslliah",
            "...bfgggggggciah", "...bfgmnnntkciah", "...bfgmoooqkciah",
            "...bfgmuqvwkciah", "...bfgppkpkkciah", "...bxccccccccihe",
            "...bjjjjjjjjjeae", "...baaaaaaaaaade", "...bddddddddddae",
            "..bebhbhbhbeiaae", ".becececececeae.", "bclcccccccccie..",
            "baaaaaaaaaaae...",
        ),
    ),
    "trash16": (
        "808080 cfcfcf e0e0d0 4f4f4f ffffff 008000 000000 606060 505050 c0c0c0 afaf90 "
        "309f30 707070 609f60 2f2f2f",
        (
            "....aaaa........", "..aaiaeeaa......", "aaggiiakeeaa....",
            "aeeggiiakbeeaa..", "abbeeaiiakbbbead", "accbbbeeiakbeaad",
            "accccllbeeeeaahd", ".accfjcafjbaahhd", ".aclffjffcbahhgd",
            ".acjfjccccbmhhg.", "..acljfcfbahhdg.", "..accfffnbahdg..",
            "..abbcfcbbhddg..", "...ddbbbbbddg...", ".....ddbbaddo...",
            ".......dddgg....",
        ),
    ),
    "drive16": (
        "707070 b0b0b0 ffffff 000000 c0c0c0 909090 cfcfcf dfdfdf 00cf00 008000",
        (
            "................", "................", "................",
            "................", "..aaaaaaaaaaaaa.", ".abbbbbbbbbbbbad",
            "accccccccccccfad", "ageeeeeeebijbfad", "ahbeeeeebbbbbfad",
            "ahaaaaaaaaaabfad", "agccccccccccbfad", "aaaaaaaaaaaaaad.",
            ".ddddddddddddd..", "................", "................",
            "................",
        ),
    ),
    "settings16": (
        "000000 cfcf60 ffff9f 808000 ffffcf ffcf9f 808080 c0c0c0 ffffff a0a0a0 6030ff "
        "ff0000 800000 f0f0f0 707070 e0e0e0",
        (
            "................", "..ddddd.........", ".dneeccd........",
            "dbbbbbbbdddddd..", "deeeeeeeeeeecba.", "deccccccbggafba.",
            "dechbggahijacba.", "decoghipahjafba.", "decabahgaaabcba.",
            "decccckaflmcfba.", "decccfkaclmffba.", "defcfcfcfcfffba.",
            "dbbbbbbbbbbbbba.", ".aaaaaaaaaaaaaa.", "................",
            "................",
        ),
    ),
    "folder16": (
        "ffff9f 9f9f00 000000 ffcf9f ffffff",
        (
            "................", "..bbbbc.........", ".beaaabc........",
            "beaaaaabccccccc.", "bbbbbbbbbbbbbbbc", "beeeeeeeeeeeeebc",
            "beaaaaaaaaadaabc", "beaaaaaaadaaadbc", "beaaaadadaadadbc",
            "beaadaaadadaddbc", "beadaadaadadadbc", "bedaadadadadddbc",
            "bbbbbbbbbbbbbbbc", ".cccccccccccccc.", "................",
            "................",
        ),
    ),
    "text": (
        "ffffff 303030 808080 000000 dfdfdf c0c0c0",
        (
            "................................", "....cccccccccccccccc............",
            "....caaaaaaaaaaaaaacc...........", "....caaaaaaaaaaaaaacfc..........",
            "....caaaaaaaaaaaaaacffc.........", "....caaabbbbbbbbbaacfffc........",
            "....caaaaaaaaaaaaaacffffc.......", "....caaaaaaaaaaaaaacfffffc......",
            "....caaabbbbbbbbaaacffffffc.....", "....caaaaaaaaaaaaaaccccccccd....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaabbbbbbbbbbbbbbbbaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaabbbbbbbbbbbbbbbbaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaabbbbbbbbbbbaaaaaaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaabbbbbbbbbbbbbbbbaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaabbbbbbbbbbbbbbbbaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaabbbbbbbbaaaaaaaaaaed....", "....caaaaaaaaaaaaaaaaaaaaaed....",
            "....caaaaaaaaaaaaaaaaaaaaaed....", "....ceeeeeeeeeeeeeeeeeeeeeed....",
            "....cddddddddddddddddddddddd....", "................................",
        ),
    ),
    "file": (
        "ffffff 000000 808080 dfdfdf c0c0c0 ff0000 0000ff 00cf00 ffff00",
        (
            "................................", "....cccccccccccccccc............",
            "....caaaaaaaaaaaaaacc...........", "....caaaaaaaaaaaaaacec..........",
            "....caaaaaaaaaaaaaaceec.........", "....caaaaaaaaaaaaaaceeec........",
            "....caaaaaaaaaaaaaaceeeec.......", "....caaaaaaaaaaaaaaceeeeec......",
            "....caaaaaaaaaaaaaaceeeeeec.....", "....caaaaaaaaaaaaaaccccccccb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....caaaaaaaabbbbaaaaaaaaadb....",
            "....caaabababbffbbbbaaaaaadb....", "....caaaaaaabbffbbhhbbaaaadb....",
            "....caaafafabbffbbhhbbaaaadb....", "....caaaaaafbbbbbbhhbbaaaadb....",
            "....caaaafaabbggbbbbbbaaaadb....", "....caaagagabbggbbiibbaaaadb....",
            "....caaaaaagbbggbbiibbaaaadb....", "....caaaaagabbbbbbiibbaaaadb....",
            "....caaabababbaabbbbbbaaaadb....", "....caaaaaaaaaaaaaabbbaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....caaaaaaaaaaaaaaaaaaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....caaaaaaaaaaaaaaaaaaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....caaaaaaaaaaaaaaaaaaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....cddddddddddddddddddddddb....",
            "....cbbbbbbbbbbbbbbbbbbbbbbb....", "................................",
        ),
    ),
    "pictures": (
        "ffffff 000000 60cfff 808080 dfdfdf 00cf30 008000 c0c0c0 000080 3060cf ffff00",
        (
            "................................", "....dddddddddddddddd............",
            "....daaaaaaaaaaaaaadd...........", "....daaaaaaaaaaaaaadhd..........",
            "....daaaaaaaaaaaaaadhhd.........", "....daaaaaaaaaaaaaadhhhd........",
            "....daaaaaaaaaaaaaadhhhhd.......", "....daaaaaaaaaaaaaadhhhhhd......",
            "....daaaaaaaaaaaaaadhhhhhhd.....", "....daaaaaaaaaaaaaaddddddddb....",
            "....daaaaaaaaaaaaaaaaaaaaaeb....", "....daabbbbbbbbbbbbbbbbbbaeb....",
            "....daabcckkccccccccccccbaeb....", "....daabckkkkcccccccccccbaeb....",
            "....daabckkkkccccccaccccbaeb....", "....daabcckkccccccaaicccbaeb....",
            "....daabcccccccccaaaiiccbaeb....", "....daabccccfcccjjjjiiicbaeb....",
            "....daabcccgffcjjjjiiiiibaeb....", "....daabccggfffjjjjjiiiibaeb....",
            "....daabcgggffffjjjjiiiibaeb....", "....daabggggfffffccggffcbaeb....",
            "....daabggggffffffggggffbaeb....", "....daabgggggffffffgggffbaeb....",
            "....daabggggggfffffggggfbaeb....", "....daabbbbbbbbbbbbbbbbbbaeb....",
            "....daaaaaaaaaaaaaaaaaaaaaeb....", "....daaaaaaaaaaaaaaaaaaaaaeb....",
            "....daaaaaaaaaaaaaaaaaaaaaeb....", "....deeeeeeeeeeeeeeeeeeeeeeb....",
            "....dbbbbbbbbbbbbbbbbbbbbbbb....", "................................",
        ),
    ),
    "audio": (
        "ffffff 000000 808080 dfdfdf c0c0c0",
        (
            "................................", "....cccccccccccccccc............",
            "....caaaaaaaaaaaaaacc...........", "....caaaaaaaaaaaaaacec..........",
            "....caaaaaaaaaaaaaaceec.........", "....caaaaaaaaaaaaaaceeec........",
            "....caaaaaaaaaaaaaaceeeec.......", "....caaaaaaaaaaaaaaceeeeec......",
            "....caaaaaaaaaaaaaaceeeeeec.....", "....caaaaaaaaaaaaaaccccccccb....",
            "....caaaaaaaaaaaaaaabbbaaadb....", "....caaaaaaaaaaabbbbbbbaaadb....",
            "....caaaaaaabbbbbbbbbbbaaadb....", "....caaaaaaabbbbbbaaabbaaadb....",
            "....caaaaaaabbaaaaaaabbaaadb....", "....caaaaaaabbaaaaaaabbaaadb....",
            "....caaaaaaabbaaaaaaabbaaadb....", "....caaaaaaabbaaaaaaabbaaadb....",
            "....caaaaaaabbaaaaaaabbaaadb....", "....caaaaaaabbaaaabbbbbaaadb....",
            "....caaaaaaabbaaabbbbbbaaadb....", "....caaaaaaabbaaabbbbbaaaadb....",
            "....caaaabbbbbaaaabbbaaaaadb....", "....caaabbbbbbaaaaaaaaaaaadb....",
            "....caaabbbbbaaaaaaaaaaaaadb....", "....caaaabbbaaaaaaaaaaaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....caaaaaaaaaaaaaaaaaaaaadb....",
            "....caaaaaaaaaaaaaaaaaaaaadb....", "....cddddddddddddddddddddddb....",
            "....cbbbbbbbbbbbbbbbbbbbbbbb....", "................................",
        ),
    ),
    "video": (
        "ffffff 000000 808080 008060 dfdfdf 90cfff 609fcf c0c0c0",
        (
            "................................", "....cccccccccccccccc............",
            "....caaaaaaaaaaaaaacc...........", "....caaaaaaaaaaaaaachc..........",
            "....caaaaaaaaaaaaaachhc.........", "....caaaaaaaaaaaaaachhhc........",
            "....caaaaaaaaaaaaaachhhhc.......", "....caaaaaaaaaaaaaachhhhhc......",
            "....caaaaaaaaaaaaaachhhhhhc.....", "....caaaaaaaaaaaaaaccccccccb....",
            "....caabbbbbbbbbbbbbbbbbbaeb....", "....caabaabffffffffffbaabaeb....",
            "....caabaabffffffffffbaabaeb....", "....caabbbbffffddffffbbbbaeb....",
            "....caabaabfffddddfffbaabaeb....", "....caabaabffddddddffbaabaeb....",
            "....caabbbbfddddddddfbbbbaeb....", "....caabaabddddddddddbaabaeb....",
            "....caabaabbbbbbbbbbbbaabaeb....", "....caabbbbggggggggggbbbbaeb....",
            "....caabaabggggggggggbaabaeb....", "....caabaabggggddggggbaabaeb....",
            "....caabbbbgggddddgggbbbbaeb....", "....caabaabggddddddggbaabaeb....",
            "....caabaabgddddddddgbaabaeb....", "....caabbbbddddddddddbbbbaeb....",
            "....caabbbbbbbbbbbbbbbbbbaeb....", "....caaaaaaaaaaaaaaaaaaaaaeb....",
            "....caaaaaaaaaaaaaaaaaaaaaeb....", "....ceeeeeeeeeeeeeeeeeeeeeeb....",
            "....cbbbbbbbbbbbbbbbbbbbbbbb....", "................................",
        ),
    ),
    "terminal": (
        "ffffff 000000 808080 000080 dfdfdf c0c0c0",
        (
            "................................", "....cccccccccccccccc............",
            "....caaaaaaaaaaaaaacc...........", "....caaaaaaaaaaaaaacfc..........",
            "....caaaaaaaaaaaaaacffc.........", "....caaaaaaaaaaaaaacfffc........",
            "....caaaaaaaaaaaaaacffffc.......", "....caaaaaaaaaaaaaacfffffc......",
            "....caaaaaaaaaaaaaacffffffc.....", "....caaaaaaaaaaaaaaccccccccb....",
            "....caaaaaaaaaaaaaaaaaaaaaeb....", "....caabbbbbbbbbbbbbbbbbbaeb....",
            "....caabddddddddddddddddbaeb....", "....caabddddddddddddddadbaeb....",
            "....caabddddddddddddddddbaeb....", "....caabbbbbbbbbbbbbbbbbbaeb....",
            "....caabbabbbbbbbbbbbbbbbaeb....", "....caabbaabbbbbbbbbbbbbbaeb....",
            "....caabbbaabbbbbbbbbbbbbaeb....", "....caabbaabbbbbbbbbbbbbbaeb....",
            "....caabbabbaaaaabbbbbbbbaeb....", "....caabbbbbbbbbbbbbbbbbbaeb....",
            "....caabbbbbbbbbbbbbbbbbbaeb....", "....caabbbbbbbbbbbbbbbbbbaeb....",
            "....caabbbbbbbbbbbbbbbbbbaeb....", "....caabbbbbbbbbbbbbbbbbbaeb....",
            "....caaaaaaaaaaaaaaaaaaaaaeb....", "....caaaaaaaaaaaaaaaaaaaaaeb....",
            "....caaaaaaaaaaaaaaaaaaaaaeb....", "....ceeeeeeeeeeeeeeeeeeeeeeb....",
            "....cbbbbbbbbbbbbbbbbbbbbbbb....", "................................",
        ),
    ),
    "executable": (
        "ffffff 808080 000080 c0c0c0 000000",
        (
            "................................", "................................",
            "................................", ".bbbbbbbbbbbbbbbbbbbbbbbbbbbbbe.",
            ".baaaaaaaaaaaaaaaaaaaaaaaaaaabe.", ".bacccccccccccccccccccccccccabe.",
            ".bacaaaccccccccccccaaaccaaacabe.", ".bacdddccccccccccccdddccdddcabe.",
            ".baceeecccccccccccceeecceeecabe.", ".bacccccccccccccccccccccccccabe.",
            ".badddddddddddddddddddddddddabe.", ".badeeeddeeeddeeedddddddddddabe.",
            ".badddddddddddddddddddddddddabe.", ".babbbbbbbbbbbbbbbbbbbbbbbbbabe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babaaaaaaaaaaaaaaaaaaaaaaababe.", ".babaaaaaaaaaaaaaaaaaaaaaaababe.",
            ".babbbbbbbbbbbbbbbbbbbbbbbbbabe.", ".bbbbbbbbbbbbbbbbbbbbbbbbbbbbbe.",
            ".eeeeeeeeeeeeeeeeeeeeeeeeeeeeee.", "................................",
            "................................", "................................",
        ),
    ),
    "text16": (
        "ffffff 808080 000000 c0c0c0",
        (
            "..bbbbbbbb......", "..baaaaaab......", "..baaaaaabb.....",
            "..babbbbabdb....", "..baaaaaabbbbc..", "..baaaaaaaaaac..",
            "..babbbbbbbbac..", "..baaaaaaaaaac..", "..babbbbbbbbac..",
            "..baaaaaaaaaac..", "..babbbbbbbbac..", "..baaaaaaaaaac..",
            "..babbbbaaaaac..", "..baaaaaaaaaac..", "..baaaaaaaaaac..",
            "..bccccccccccc..",
        ),
    ),
    "file16": (
        "ffffff 000000 808080 c0c0c0 ff0000 00cf00 0000ff ffff00",
        (
            "..cccccccc......", "..caaaaaac......", "..caaaaaacc.....",
            "..caaaaaacdc....", "..caaaaaaccccb..", "..caaaaaaaaaab..",
            "..caaaabbbbbab..", "..cababbebfbab..", "..caaaabbbbbab..",
            "..cababbgbhbab..", "..caaaabbbbbab..", "..caaaaaaaaaab..",
            "..caaaaaaaaaab..", "..caaaaaaaaaab..", "..caaaaaaaaaab..",
            "..cbbbbbbbbbbb..",
        ),
    ),
}

_ALIASES = {
    "home": "folder", "disk": "drive", "image": "pictures", "music": "audio",
    "recycle": "trash", "control": "settings", "printer": "printers",
}


@lru_cache(maxsize=None)
def _surface(name):
    palette, rows = _GLYPHS[name]
    colors = {".": 0}
    for index, shade in zip(_INDEX, palette.split()):
        colors[index] = 0xff000000 | int(shade, 16)
    # Both the array and Cairo's ARGB32 format use native byte order.
    pixels = array("I", (colors[ch] for row in rows for ch in row))
    n = len(rows)
    return cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32, n, n, 4*n)


@lru_cache(maxsize=96)
def panel_icon(stem, small=False):
    if not stem.isalnum():
        raise ValueError("Invalid Control Panel resource")
    if stem == "update":
        import update_icons
        return update_icons._surface(16 if small else 32)
    if stem=="bluetooth":
        import bluetooth_icons
        size = 16 if small else 32
        tile = cairo.ImageSurface(cairo.FORMAT_ARGB32,size,size)
        bluetooth_icons.draw(cairo.Context(tile),0,0,size)
        return tile
    path = Path(__file__).with_name("panel_icons") / (stem + ("16" if small else "") + ".png")
    return cairo.ImageSurface.create_from_png(str(path))


def draw(cr, key, x, y, size=32, disabled=False):
    """Draw one square glyph. Use the hand-tuned 16px variant when available."""
    if size <= 0:
        return
    if key.startswith("panel:"):
        tile = panel_icon(key[6:], size <= 16)
        cr.save()
        cr.set_source_surface(tile, x, y)
        cr.paint()
        cr.restore()
        return
    key = _ALIASES.get(key, key)
    if disabled and key + "_disabled" in _GLYPHS:
        key += "_disabled"
        disabled = False
    if key not in _GLYPHS:
        key = "file"
    if size <= 16 and key + "16" in _GLYPHS:
        key += "16"
    tile = _surface(key)
    scale = size / tile.get_width()
    cr.save()
    cr.translate(x, y)
    cr.scale(scale, scale)
    if disabled:
        cr.set_source_rgb(1, 1, 1)
        cr.mask_surface(tile, 1, 1)
        cr.set_source_rgb(128/255, 128/255, 128/255)
        cr.mask_surface(tile, 0, 0)
    else:
        cr.set_source_surface(tile, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
    cr.restore()
