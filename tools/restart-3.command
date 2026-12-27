#!/bin/zsh -f
set -eu
umask 077
exec /usr/bin/caffeinate -i /usr/bin/python3 -IBu "${0:A:h}/restart_three.py"
