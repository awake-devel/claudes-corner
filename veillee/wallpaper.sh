#!/bin/sh
# Runs the village as the desktop background, in a kitty panel behind everything.
here=$(dirname "$(readlink -f "$0")")
exec kitten panel --edge=background ${OUTPUT:+--output-name="$OUTPUT"} --focus-policy=not-allowed \
  --class=claude-veillee-wallpaper --config="$here/wallpaper.conf" "$here/veillee" --wallpaper --fps "${FPS:-10}" "$@"
