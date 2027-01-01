# Source in a POSIX shell. Do not mask an existing program, function or alias.
if command -v ag >/dev/null 2>&1; then
    printf '%s\n' 'ag already exists; use agtoosa update instead.' >&2
elif command -v agtoosa >/dev/null 2>&1; then
    ag() { command agtoosa "$@"; }
else
    printf '%s\n' 'Install agtoosa before enabling the ag shorthand.' >&2
fi
