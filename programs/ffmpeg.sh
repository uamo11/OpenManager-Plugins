# mediatool convert FILE FORMAT | compress FILE QUALITY SIZE | cut FILE START END EXACT
task=$1 file=$2
[ -f "$file" ] || fail "mediatool convert|compress|cut FILE ..."
base=${file%.*}
type=$(printf %s "${file##*.}" | tr 'A-Z' 'a-z')
video="-map 0:V:0 -map 0:a:0? -c:v libx264 -preset veryfast -pix_fmt yuv420p -movflags +faststart -c:a aac"
even="scale=trunc(iw/2)*2:trunc(ih/2)*2"
encode() { # encode OUTPUT ARGUMENTS OF FFMPEG...
    out=$1; shift
    echo "$CONVERTING ${out##*/}"
    partial=$out
    { ffmpeg -nostdin -hide_banner -v error -nostats -progress pipe:1 "$@" "$out" || echo failed=1; } | awk -F= -v "total=$total" '
        BEGIN { total += 0 }
        $1 == "out_time_us" { time = $2 / 1000000 }
        $1 == "speed" { speed = $2; gsub(/ |N\/A/, "", speed) }
        $1 == "progress" {
            part = total > 0 ? 100 * time / total : 0
            text = total > 0 ? sprintf("%d %%", part > 100 || $2 == "end" ? 100 : part) : sprintf("%d:%02d", time / 60, time % 60)
            printf "\r%s  %s   ", text, speed
            fflush()
        }
        $1 == "failed" { failed = 1 }
        END { print ""; exit failed }' || return 1
    partial=
}
# What a conversion that did not finish leaves is not a video.
trap 'rm -rf "${work:?}"; [ -z "$partial" ] || rm -f "$partial"' EXIT
partial=
total=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$file" < /dev/null 2> /dev/null)
size() { du -h "$1" | cut -f1; }
is_video() { ffprobe -v error -select_streams V -show_entries stream=index -of csv=p=0 "$file" < /dev/null | grep -q .; }
case $task in
    convert)
        out=$(free "$base" ".$3")
        case $3 in
            mp3|m4a|ogg|flac|wav) ;;
            *) is_video || fail "$NO_VIDEO" ;;
        esac
        case $3 in
            mp4) encode "$out" -i "$file" $video -crf 21 -vf "$even" -b:a 160k ;;
            mkv) encode "$out" -i "$file" -map 0:V -map 0:a? -c copy ;;
            webm) encode "$out" -i "$file" -map 0:V:0 -map 0:a:0? -c:v libvpx-vp9 -crf 34 -b:v 0 -deadline realtime -cpu-used 6 -row-mt 1 -c:a libopus -b:a 128k ;;
            gif) encode "$out" -i "$file" -an -filter_complex "[0:V:0]fps=12,scale='min(480,iw)':-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" ;;
            mp3) encode "$out" -i "$file" -map 0:a:0 -c:a libmp3lame -q:a 2 ;;
            m4a) encode "$out" -i "$file" -map 0:a:0 -c:a aac -b:a 192k -movflags +faststart ;;
            ogg) encode "$out" -i "$file" -map 0:a:0 -c:a libopus -b:a 128k ;;
            flac|wav) encode "$out" -i "$file" -map 0:a:0 ;;
            *) fail "$3?" ;;
        esac || fail ;;
    compress)
        is_video || fail "$NO_VIDEO"
        case $3 in high) crf=24 ;; low) crf=33 ;; *) crf=28 ;; esac
        # The short side, whichever way the video is.
        case $4 in
            [1-9]*) scale="scale='if(gt(iw,ih),-2,trunc(min($4,iw)/2)*2)':'if(gt(iw,ih),trunc(min($4,ih)/2)*2,-2)'" ;;
            *) scale=$even ;;
        esac
        encode "$(free "$base ($SMALLER)" .mp4)" -i "$file" $video -crf "$crf" -vf "$scale" -b:a 112k || fail
        echo "$(size "$file") → $(size "$out")" ;;
    cut)
        start=${3:-0} end=$4 total=
        case $start$end in *[!0-9:.]*) fail "$TIMES" ;; esac
        if [ "$5" = true ] && is_video; then
            encode "$(free "$base ($CUT)" .mp4)" -ss "$start" ${end:+-to "$end"} -i "$file" $video -crf 18 -vf "$even" -b:a 192k
        else
            encode "$(free "$base ($CUT)" ".$type")" -ss "$start" ${end:+-to "$end"} -i "$file" -map 0:v? -map 0:a? -c copy -avoid_negative_ts make_zero
        fi || fail "$TIMES" ;;
    *) fail "mediatool convert|compress|cut FILE ..." ;;
esac
saved "$out"
