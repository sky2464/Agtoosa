#!/bin/sh
# Held-out fixture: not used for tuning parsers.
# fake() { :; }
backup() { tar cf out.tar . ; }
function restore { tar xf out.tar; }
msg="cleanup() { rm -rf x; }"
main() { backup; restore; }
