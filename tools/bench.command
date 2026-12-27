#!/bin/zsh -f
set -eu
umask 077
entry="${0:A:h}/abc_main.py"
if [[ " $* " == *" run "* ]]; then
    exec /usr/bin/caffeinate -i /usr/bin/python3 -IBu "$entry" "$@"
fi
exec /usr/bin/python3 -IBu "$entry" "$@"
