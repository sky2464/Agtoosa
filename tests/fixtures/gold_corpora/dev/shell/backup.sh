#!/bin/bash
# function commented_out() { :; }
snapshot() {
  echo "function fake_in_string() { :; }"
  cleanup
}
cleanup() {
  rm -rf /tmp/snap
}
snapshot
