#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
libfprint_src="$project_dir/kode/libfprint"
patch_file="$project_dir/patch/libfprint-acer-e340.patch"

dev_so="$project_dir/build/libfprint/libfprint/libfprint-2.so.2.0.0"
sys_build_so="$project_dir/build/libfprint-sistem/libfprint/libfprint-2.so.2.0.0"
sys_installed_so="/usr/local/lib/fprintd-acer-e340/libfprint-2.so.2"

fprintd_build="$project_dir/build/fprintd/src/fprintd"
fprintd_installed="/usr/local/lib/fprintd-acer-e340/fprintd"

sha_or_missing() {
    local path=$1
    if [[ -f "$path" ]]; then
        sha256sum "$path" | awk '{print $1}'
    else
        printf 'TIDAK_ADA'
    fi
}

check_ldd() {
    local target=$1
    local ld_dir=${2:-}
    if [[ ! -f "$target" ]]; then
        printf '  [SKIP] %s (file tidak ada)\n' "$target"
        return 0
    fi
    local missing
    if [[ -n "$ld_dir" ]]; then
        missing=$(LD_LIBRARY_PATH="$ld_dir" ldd "$target" | grep 'not found' || true)
    else
        missing=$(ldd "$target" | grep 'not found' || true)
    fi
    if [[ -n "$missing" ]]; then
        printf '  [FAIL] %s memiliki dependensi hilang:\n%s\n' "$target" "$missing"
        return 1
    fi
    printf '  [OK]   %s (semua shared library ditemukan)\n' "$target"
}

echo "=== 1. Sinkronisasi Patch libfprint ==="
if [[ -d "$libfprint_src/.git" ]]; then
    if git -C "$libfprint_src" apply --check --reverse "$patch_file" 2>/dev/null; then
        echo "  [OK]   patch/libfprint-acer-e340.patch dapat di-reverse-apply ke kode/libfprint (git)"
    else
        echo "  [WARN] patch/libfprint-acer-e340.patch tidak cocok atau belum sinkron dengan kode/libfprint"
    fi
elif command -v patch >/dev/null 2>&1; then
    if patch --dry-run --silent -R -p1 -d "$libfprint_src" -i "$patch_file" >/dev/null 2>&1; then
        echo "  [OK]   patch/libfprint-acer-e340.patch dapat di-reverse-apply ke kode/libfprint (patch)"
    else
        echo "  [WARN] patch/libfprint-acer-e340.patch tidak cocok atau belum sinkron dengan kode/libfprint"
    fi
else
    echo "  [SKIP] git (.git) maupun tool patch tidak tersedia"
fi

echo "=== 2. Hash SHA-256 Biner libfprint & fprintd ==="
h_dev=$(sha_or_missing "$dev_so")
h_sys_build=$(sha_or_missing "$sys_build_so")
h_sys_inst=$(sha_or_missing "$sys_installed_so")
h_fprintd_build=$(sha_or_missing "$fprintd_build")
h_fprintd_inst=$(sha_or_missing "$fprintd_installed")

printf '  build/libfprint:           %s\n' "$h_dev"
printf '  build/libfprint-sistem:    %s\n' "$h_sys_build"
printf '  /usr/local/.../libfprint:  %s\n' "$h_sys_inst"
if [[ "$h_sys_build" != "TIDAK_ADA" && "$h_sys_build" == "$h_sys_inst" ]]; then
    echo "  [OK]   build/libfprint-sistem sinkron dengan biner terpasang di sistem"
else
    echo "  [WARN] build/libfprint-sistem BERBEDA dengan biner terpasang di sistem (perlu deploy ulang jika ingin aktif di sistem)"
fi

printf '  build/fprintd:             %s\n' "$h_fprintd_build"
printf '  /usr/local/.../fprintd:    %s\n' "$h_fprintd_inst"
if [[ "$h_fprintd_build" != "TIDAK_ADA" && "$h_fprintd_build" == "$h_fprintd_inst" ]]; then
    echo "  [OK]   build/fprintd sinkron dengan biner terpasang di sistem"
else
    echo "  [WARN] build/fprintd BERBEDA dengan biner terpasang di sistem"
fi

echo "=== 3. Dependensi Shared Library Runtime (ldd) ==="
check_ldd "$sys_build_so"
check_ldd "$sys_installed_so"
check_ldd "$fprintd_installed" "/usr/local/lib/fprintd-acer-e340"

echo "=== 4. Deteksi Perangkat USB 10a5:e340 ==="
if command -v lsusb >/dev/null 2>&1; then
    usb_out=$(lsusb -d 10a5:e340 || true)
    if [[ -n "$usb_out" ]]; then
        printf '  [OK]   %s\n' "$usb_out"
    else
        echo "  [WARN] Sensor 10a5:e340 tidak terdeteksi di lsusb"
    fi
else
    echo "  [SKIP] lsusb tidak tersedia"
fi
