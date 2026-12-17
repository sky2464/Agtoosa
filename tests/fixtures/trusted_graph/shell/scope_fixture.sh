#!/bin/bash
# function commented_out() { echo no; }
deploy() {
  echo "function fake_in_string() { :; }"
  build_image
}
build_image() {
  docker build .
}
deploy
