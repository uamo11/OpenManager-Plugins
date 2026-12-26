# download LINK QUALITY LIST SUBTITLES: saves it in this folder.
link=$1 quality=$2 list=$3 subtitles=$4
[ -n "$link" ] || fail "download LINK [best|1080|720|480|mp3|m4a]"
# The sites change often, and an old version stops working.
if [ -z "$(find /root/.om-yt-dlp/checked -mtime -2 2> /dev/null)" ]; then
    echo "$UPDATING"
    yt-dlp -U > /dev/null 2>&1
    touch /root/.om-yt-dlp/checked
fi
case $quality in
    mp3) set -- -x --audio-format mp3 --audio-quality 2 ;;
    m4a) set -- -f "ba[ext=m4a]/ba/b" -x --audio-format m4a ;;
    [1-9]*) set -- -S "res:$quality,vcodec:h264,acodec:aac" --merge-output-format mp4/mkv ;;
    *) set -- -f "bv*+ba/b" --merge-output-format mp4/mkv ;;
esac
if [ "$list" = true ]; then set -- "$@" --yes-playlist; else set -- "$@" --no-playlist; fi
if [ "$subtitles" = true ]; then
    language=${LANGUAGE%%_*}
    [ "$language" != in ] || language=id
    set -- "$@" --embed-subs --write-subs --sub-langs "${language:-en}.*,en.*"
fi
yt-dlp "$@" --js-runtimes quickjs --no-mtime --windows-filenames --progress -P "temp:$work" \
    -o "%(title).120B [%(id)s].%(ext)s" --print-to-file after_move:filepath "$work/files" -- "$link"
code=$?
[ -s "$work/files" ] || fail
if [ "$(wc -l < "$work/files")" = 1 ]; then
    done=$(cat "$work/files")
    case $done in /*) ;; *) done=$PWD/$done ;; esac
    saved "$done"
else
    saved "$PWD"
fi
exit $code
