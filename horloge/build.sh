#!/bin/sh
# One file and its words, no crates. phrases.txt comes from phrases.rs, see its first lines.
cd "$(dirname "$0")" && exec rustc --edition 2021 -O -C strip=symbols horloge.rs -o horloge
