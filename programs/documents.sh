# document FORMAT FILE: converts a text document, a spreadsheet or a presentation.
[ "$1" != --version ] || { abiword --version 2> /dev/null; exit; }
format=$1 file=$2
[ -f "$file" ] || fail "document FORMAT FILE"
name=${file##*/} base=${file%.*}
type=$(printf %s "${file##*.}" | tr 'A-Z' 'a-z')
result="$work/out.$format"
broken() { cat "$work/log" >&2; fail; }
sheets() { # A CSV has one sheet: with several they go in a folder.
    out=$(free "$base (CSV)" "")
    mkdir "$out" || fail
    for sheet in "$work"/result/*; do
        title=${sheet##*/}
        cp "$sheet" "$out/${title#in-}" || fail
    done
    saved "$out"
    exit
}
office() { [ -x /usr/bin/soffice ]; }
with_office() {
    case $format in
        txt) to="txt:Text (encoded):UTF8" ;;
        csv) to="csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false,-1" ;;
        *) to=$format ;;
    esac
    cp "$file" "$work/in.$type" && mkdir "$work/result" || fail
    soffice -env:UserInstallation=file:///root/.om-documents/office --headless --norestore \
        --convert-to "$to" --outdir "$work/result" "$work/in.$type" > "$work/log" 2>&1
    set -- "$work"/result/*
    [ -e "$1" ] || broken
    [ $# = 1 ] || sheets
    mv "$1" "$result"
}
echo "$CONVERTING $name"
if office; then with_office; else
    case $type in
        ppt|pps)
            [ "$format" = txt ] || fail "$OFFICE"
            catppt -d utf-8 "$file" > "$result" 2> "$work/log" ;;
        pptx|ppsx|odp) fail "$OFFICE" ;;
        xls|xlsx|xlsm|ods|csv)
            if [ "$format" = csv ]; then
                mkdir "$work/result" && ssconvert -S -T Gnumeric_stf:stf_csv "$file" "$work/result/%s.csv" > "$work/log" 2>&1
                set -- "$work"/result/*
                [ -e "$1" ] || broken
                [ $# = 1 ] || sheets
                mv "$1" "$result"
            else
                ssconvert "$file" "$result" > "$work/log" 2>&1
            fi ;;
        *) abiword --to="$format" --exp-props="embed-images: yes" -o "$result" "$file" > "$work/log" 2>&1 ;;
    esac
fi
[ -s "$result" ] || broken
out=$(free "$base" ".$format")
cp "$result" "$out" || fail
saved "$out"
