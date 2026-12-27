#!/bin/zsh -f
# One-time continuation of the first 99-minute ABC run after a queued Glimmer unload.
set -eu
umask 077
bench="${0:A:h}/bench.command"
"$bench" plan --repeat 2 --reuse-a 1 --b-minutes 99
"$bench" recover --repeat 1
exec "$bench" run --repeat 2 --reuse-a 1 --b-minutes 99
