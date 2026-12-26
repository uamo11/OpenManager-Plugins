# ocr text|pdf FILE: writes the text of an image or PDF, or a PDF whose text can be searched and copied.
kind=$1 file=$2
[ -f "$file" ] || fail "ocr text|pdf FILE"
languages=$(cat /root/.om-ocr/languages)
[ "$kind" = pdf ] || kind=txt
read_page() { # read_page IMAGE OUTPUT [OPTIONS]
    # Mode 1 also turns the photos taken sideways.
    tesseract "$1" "$2" -l "$languages" --psm 1 $3 "$kind" 2> "$work/log" || { cat "$work/log" >&2; fail; }
}
echo "$READING ($languages)"
case $file in
    *.[Pp][Dd][Ff])
        pages=$(pdfinfo "$file" | sed -n 's/^Pages: *//p')
        [ -n "$pages" ] || fail
        page=1
        while [ "$page" -le "$pages" ]; do
            printf '\r%s %d/%d ' "$PAGE" "$page" "$pages"
            # Read in grey; the new PDF keeps the colours.
            if [ "$kind" = pdf ]; then format=-jpeg image="$work/page.jpg"; else format=-gray image="$work/page.pgm"; fi
            pdftoppm -r 200 $format -f "$page" -l "$page" -singlefile "$file" "$work/page" || fail
            read_page "$image" "$work/$(printf 'out%06d' "$page")" "--dpi 200"
            page=$((page + 1))
        done
        echo ;;
    *) read_page "$file" "$work/out" "" ;;
esac
if [ "$kind" = pdf ]; then
    set -- "$work"/out*.pdf
    result="$work/all.pdf"
    if [ $# = 1 ]; then result=$1; else pdfunite "$@" "$result" || fail; fi
    out=$(free "${file%.*} (OCR)" .pdf)
else
    result="$work/all.text"
    cat "$work"/out*.txt | tr '\f' '\n' > "$result"
    grep -q '[^[:space:]]' "$result" || fail "$EMPTY"
    out=$(free "${file%.*}" .txt)
fi
cp "$result" "$out" || fail
saved "$out"
