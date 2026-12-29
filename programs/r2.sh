# r2-decompiler report|decompile|disasm FILE [FUNCTION] [FILTER]: what a program or a library has inside.
# FUNCTION: its name, or its address (0x...). FILTER: only the functions and texts with it.
engine=/root/.om-r2/bin/r2om
[ "$1" != --version ] || exec "$engine" --version
action=$1 file=$2 function=$3 filter=$4
[ -f "$file" ] || fail
ask() { # ask COMMAND...: the answer of r2om, in $work/answer
    if ! "$engine" "$@" > "$work/answer"; then fail "$(jq -r '.error // empty' "$work/answer" 2> /dev/null)"; fi
}
base=$(dirname "$file")/$(basename "$file")
echo "$ANALYSING"
case $action in
    report)
        ask info "$file"
        jq -r '"\(.file | split("/") | last)\n\(.format)  \(.arch) \(.bits)  \(.endian)  entry \(.entry)",
            "\n== Sections (\(.sections | length)) ==", (.sections[] | "\(.vaddr)  \(.perm)  \(.size)  \(.name)"),
            "\n== Imports (\(.imports | length)) ==", (.imports[] | "\(.plt)  \(.name)"),
            "\n== Exports (\(.exports | length)) ==", (.exports[] | "\(.vaddr)  \(.size)  \(.name)")' "$work/answer" > "$work/report" || fail
        ask functions "$file" --filter "$filter"
        jq -r '"\n== Functions (\(.total)) ==", (.functions[] | "\(.addr)  \(.size)  \(.name)")' "$work/answer" >> "$work/report" || fail
        ask strings "$file" --filter "$filter"
        jq -r '"\n== Strings (\(.total)) ==", (.strings[] | "\(.vaddr)  \(.section)  \(.string | @json)")' "$work/answer" >> "$work/report" || fail
        out=$(free "$base (report)" .txt) ;;
    decompile | disasm)
        [ -n "$function" ] || fail "$WHICH"
        ask "$action" "$file" "$function"
        jq -r '"// \(.name)  \(.addr)\n", (.c // .asm)' "$work/answer" > "$work/report" || fail
        name=$(jq -r '.name' "$work/answer" | tr -c 'A-Za-z0-9._\n-' _ | cut -c 1-60)
        [ $action = decompile ] && ext=.c || ext=.asm
        out=$(free "$base - ${name:-code}" $ext) ;;
    *) fail ;;
esac
mv "$work/report" "$out" || fail
saved "$out"
