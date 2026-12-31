select(length == 1) | .[0]
| select(.name | test("^(DP|HDMI-A|USB-C|DVI-D)-[0-9-]+$"))
| .name as $output
| [.availableModes[]
   | select(test("^5120x1440@[0-9]+(\\.[0-9]+)?Hz$"))
   | rtrimstr("Hz")]
| max_by(split("@")[1] | tonumber)
| select(. != null)
| "hl.monitor({output=\($output|@json), mode=\(.|@json), position=\"auto\", scale=1})"
