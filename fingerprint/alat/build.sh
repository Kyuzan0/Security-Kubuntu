#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source_dir="$project_dir/kode/libfprint"
build_dir="$project_dir/build/libfprint"
probe_dir="$project_dir/build/bin"

mkdir -p -- "$probe_dir" "$project_dir/build/tmp"
export TMPDIR="$project_dir/build/tmp"
cd -- "$project_dir"

if [[ ! -f "$build_dir/meson-private/coredata.dat" ]]; then
    meson setup "$build_dir" "$source_dir" \
        -Ddrivers=fpc_disum -Ddoc=false -Dintrospection=false \
        -Dinstalled-tests=false -Dgtk-examples=false \
        -Dudev_rules=disabled -Dudev_hwdb=disabled
fi

meson compile -C "$build_dir"
read -r -a usb_flags <<< "$(pkg-config --cflags --libs libusb-1.0)"
cc -std=c11 -Wall -Wextra -Werror -O2 "$project_dir/alat/fpc-e340-usb-probe.c" \
    "${usb_flags[@]}" -o "$probe_dir/fpc-e340-usb-probe"


headers="$source_dir/libfprint"
library="$build_dir/libfprint"
read -r -a match_flags <<< "$(pkg-config --cflags --libs gio-2.0 opencv4)"
c++ -std=c++17 -Wall -Wextra -Werror -O2 \
    -I"$headers" -I"$headers/sigfm" -I"$library" \
    "$project_dir/alat/fpc-e340-match-probe.cpp" "$library/sigfm/libsigfm.a" \
    -L"$library" -lfprint-2 "${match_flags[@]}" -o "$probe_dir/fpc-e340-match-probe"
