#!/usr/bin/env bash
# Takes only an empty workspace. Every test client exits on its own as a safety net.
set -euo pipefail
test "$(hyprctl -j activeworkspace | jq -r .windows)" = 0 || { echo "Select an empty workspace first."; exit 1; }
prefix="vapor98se-probe-$$-"
cleanup() {
  hyprctl -j clients | jq -r --arg pre "$prefix" '.[] | select(.class|startswith($pre)) | .pid' | xargs -r kill -TERM || :
}
trap cleanup EXIT
for i in 1 2 3 4 5; do
  hyprctl eval "hl.exec_cmd('foot -a $prefix$i -T test-$i sleep 45')" >/dev/null
  for j in {1..30}; do
    sleep .1
    a=$(hyprctl -j clients | jq --arg pre "$prefix" '[.[] | select(.class|startswith($pre))] | sort_by(.class)')
    if [[ $(jq length <<<"$a") == "$i" ]]; then break; fi
  done
  jq -c --arg n "$i" '{step:$n,rectangles:map([.at[],.size[]])}' <<<"$a"
  jq -e --argjson n "$i" '
    length == $n and all(.[]; .floating == false)
    and (.[0].at[0] + .[0].size[0] / 2 == 2560)
    and (.[0].size[0] > 2840 and .[0].size[0] <= 2880 and .[0].size[1] > 1360)
    and (to_entries | all(.[]; .key==0 or (.value.size[0] >= 1080 and .value.size[0] <= 1120
      and (if .key%2 == 1 then .value.at[0] < 20 else .value.at[0] >= 4000 end))))
    and (if $n>3 then .[3].at[1] >= (.[1].at[1]+.[1].size[1]) else true end)
    and (if $n>4 then .[4].at[1] >= (.[2].at[1]+.[2].size[1]) else true end)
  ' <<<"$a" >/dev/null
done
echo "PASS: stable center, left, right, lower left, lower right"
