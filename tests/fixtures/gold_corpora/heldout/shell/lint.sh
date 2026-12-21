#!/bin/bash
# function block_ghost() { :; }
run_checks() {
  echo "function quoted_ghost() { :; }"
  report
}
report() {
  echo done
}
run_checks
