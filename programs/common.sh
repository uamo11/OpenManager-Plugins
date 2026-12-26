free() { # free DIR/NAME .EXT: a name that nothing has yet
    free=$1$2; n=2
    while [ -e "$free" ]; do free="$1 ($n)$2"; n=$((n + 1)); done
    printf %s "$free"
}
fail() { echo "✗ ${1:-$FAILED}" >&2; exit 1; }
saved() {
    echo "✓ $SAVED: $1"
    [ ! -x /usr/local/bin/xdg-open ] || xdg-open "$1"
}
work=$(mktemp -d) || exit 1
trap 'rm -rf "${work:?}"' EXIT
trap 'exit 130' INT TERM HUP
