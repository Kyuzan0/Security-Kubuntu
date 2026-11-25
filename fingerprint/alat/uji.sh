#!/usr/bin/env bash
set -euo pipefail
umask 077

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build_dir="$project_dir/build/libfprint"

if [[ $# -ne 1 ]]; then
    printf 'Pemakaian: %s unit|daftar|status-usb|inisialisasi-usb|tanpa-sentuhan|batal|ambil-gambar|daftar-jari|bandingkan\n' "$0" >&2
    exit 2
fi

mode=$1
case "$mode" in
    unit|daftar|status-usb|inisialisasi-usb|tanpa-sentuhan|batal|ambil-gambar|daftar-jari|bandingkan) ;;
    *)
        printf 'Mode tidak dikenal: %s\n' "$mode" >&2
        exit 2
        ;;
esac

if [[ ! -x "$build_dir/tests/fpc-disum-hw-probe" ]]; then
    printf 'Build belum tersedia. Jalankan %s/alat/build.sh.\n' "$project_dir" >&2
    exit 1
fi

run_dir=$(mktemp -d "$project_dir/pengujian/hasil/$(date +%Y%m%d-%H%M%S)-$mode.XXXXXXXX")
mkdir -p -- "$run_dir/tmp"
export TMPDIR="$run_dir/tmp"
cd -- "$run_dir"
printf 'Hasil uji: %s\n' "$run_dir"

if [[ $mode == unit ]]; then
    meson test -C "$build_dir" --print-errorlogs |& tee "$run_dir/konsol.log"
    exit
fi

root_command=()
if (( EUID != 0 )); then
    root_command=(sudo --)
fi

probe="$build_dir/tests/fpc-disum-hw-probe"
command=()
case "$mode" in
    daftar) command=("$probe" list) ;;
    status-usb) command=("$project_dir/build/bin/fpc-e340-usb-probe" status) ;;
    inisialisasi-usb) command=("$project_dir/build/bin/fpc-e340-usb-probe" init) ;;
    tanpa-sentuhan) command=("$probe" negative --output-dir "$run_dir/metadata") ;;
    batal) command=("$probe" cancel --cancel-after-ms 1000 --output-dir "$run_dir/metadata") ;;
    ambil-gambar) command=("$probe" capture --output-dir "$run_dir/metadata") ;;
    bandingkan) command=("$project_dir/build/bin/fpc-e340-match-probe") ;;
    daftar-jari) command=("$build_dir/tests/fpc-disum-enroll-probe" --verify-attempts 2 --negative-last) ;;
esac

status=0
"${root_command[@]}" env TMPDIR="$TMPDIR" LD_LIBRARY_PATH="$build_dir/libfprint" \
    stdbuf -oL -eL "${command[@]}" |& tee "$run_dir/konsol.log" || status=$?
if (( EUID != 0 )) && [[ -d "$run_dir/metadata" ]]; then
    sudo -- chown -RP -- "$(id -u):$(id -g)" "$run_dir/metadata"
fi
exit "$status"
