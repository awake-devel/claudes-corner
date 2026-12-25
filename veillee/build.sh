#!/bin/sh
# One file, no crates.
cd "$(dirname "$0")" && exec rustc --edition 2021 -O -C strip=symbols veillee.rs -o veillee
