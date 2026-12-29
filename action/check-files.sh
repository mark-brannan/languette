#!/usr/bin/env bash
# action.yml's step: `languette check` on each tracked file $FILES matches (git pathspecs, one
# per line), from the checkout. A refused file is an error annotation; a guard's note, or a file
# with no verdict, a warning. A file too nested for the guards to read passes, counted as unread.
# Exits 1 when any file is refused, or when every check ended with no verdict.
set -euo pipefail

main=$(dirname "${BASH_SOURCE[0]}")/../languette/__main__.py

# GitHub's escapes for a workflow command, so text from a script cannot start one of its own.
data() { local s=${1//'%'/%25}; s=${s//$'\r'/%0D}; printf %s "${s//$'\n'/%0A}"; }
prop() { local s; s=$(data "$1"); s=${s//:/%3A}; printf %s "${s//,/%2C}"; }
annotate() { printf '::%s file=%s,title=languette check::%s\n' "$1" "$(prop "$2")" "$(data "$3")"; }

specs=()
while IFS= read -r line; do
    [ -z "$line" ] || specs+=("$line")
done <<<"${FILES:-}"
[ "${#specs[@]}" -gt 0 ] || { echo "::error title=languette check::files is empty"; exit 1; }

list=$(mktemp)
trap 'rm -f "$list"' EXIT
git ls-files -z -- "${specs[@]}" >"$list"

seen=0 judged=0 unread=0 bad=0
while IFS= read -r -d '' file <&3; do
    [ -f "$file" ] || continue             # a submodule, or a link to nothing
    seen=$((seen + 1))
    code=0
    out=$(python3 -I "$main" check <"$file" 2>&1) || code=$?
    case $code in
        0)  # messages.py's not_read
            case $out in
                *"allowed, but no guard checked this command"*) unread=$((unread + 1)) ;;
                *) judged=$((judged + 1)) ;;
            esac
            [ "$out" = "✓ pass" ] || annotate warning "$file" "$out" ;;
        1) judged=$((judged + 1)); bad=$((bad + 1)); annotate error "$file" "$out" ;;
        *) annotate warning "$file" "no verdict: $out" ;;
    esac
done 3<"$list"

[ "$seen" -gt 0 ] || { echo "::error title=languette check::no tracked file matches files"; exit 1; }
echo "languette check: $judged of $seen judged, $unread unread, $bad refused"
[ $((judged + unread)) -gt 0 ] || { echo "::error title=languette check::no file got a verdict"; exit 1; }
[ "$bad" -eq 0 ]
