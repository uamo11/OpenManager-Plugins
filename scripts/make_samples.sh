#!/usr/bin/env bash
# The files that test_plugins.py uses, as a person would have them: nothing here is of anybody.
set -euo pipefail
mkdir -p "$1"; cd "$1"
font=$(fc-match -f '%{file}' DejaVuSans)
convert -size 1000x900 xc:white -font "$font" -fill black -pointsize 52 -annotate +60+110 'Blue Mountain Coffee' \
    -pointsize 36 -annotate +60+200 'Invoice 48213\n\n2 x House blend           11.80\n1 x Oat cookie             2.40\n\nTotal                    14.20' \
    -annotate +60+720 'Thank you, see you on the mountain!' receipt.png
cat > report.html <<'H'
<html><body><h1>Trip report</h1><p>We left at seven with <b>four people</b> and <i>two tents</i>. The path follows the river for the first six kilometres and then climbs to the pass.</p>
<table border="1"><tr><td>Day</td><td>Distance</td><td>Climb</td></tr><tr><td>1</td><td>14 km</td><td>820 m</td></tr><tr><td>2</td><td>11 km</td><td>640 m</td></tr></table>
<p>The hut has water all year. Bring your own stove.</p></body></html>
H
printf 'Month,Coffee,Tea\nJanuary,120,45\nFebruary,135,50\nMarch,160,62\n' > sales.csv
soffice --headless --convert-to 'doc:MS Word 97' report.html
soffice --headless --convert-to xls sales.csv
ffmpeg -v error -f lavfi -i testsrc2=s=1280x720:r=30:d=12 -f lavfi -i sine=d=12 -c:v libx264 -pix_fmt yuv420p -c:a aac video.mp4
cat > hello.lua <<'L'
local json, lfs = require("cjson"), require("lfs")
print("Hello from " .. _VERSION)
for name in lfs.dir(".") do
    if name:sub(1, 1) ~= "." then print(string.format("%9d  %s", lfs.attributes(name, "size"), name)) end
end
local out = assert(io.open("hello.txt", "w"))
out:write(_VERSION, " ", #arg, " ", json.encode({ 1, 2, { ok = true } }), " ", table.concat(arg, "|"), "\n")
out:close()
L
rm report.html sales.csv
