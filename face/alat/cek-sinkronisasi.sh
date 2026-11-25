#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

helper_src="$project_dir/aplikasi/howdy-manager-helper"
helper_dst="/usr/local/libexec/howdy-manager-helper"

route_src="$project_dir/aplikasi/pam-biometric-route"
route_dst="/usr/local/libexec/pam-biometric-route"

policy_src="$project_dir/aplikasi/id.local.howdy-manager.policy"
policy_dst="/usr/share/polkit-1/actions/id.local.howdy-manager.policy"

config_src="$project_dir/konfigurasi/howdy-config.ini"
config_dst="/etc/howdy/config.ini"

pam_howdy="/usr/lib/security/howdy/pam_howdy.so"

sha_or_missing() {
    local path=$1
    if [[ -f "$path" ]]; then
        sha256sum "$path" | awk '{print $1}'
    else
        printf 'TIDAK_ADA'
    fi
}

check_sync() {
    local label=$1
    local src=$2
    local dst=$3
    local h_src h_dst
    h_src=$(sha_or_missing "$src")
    h_dst=$(sha_or_missing "$dst")
    printf '  %-24s %s\n' "$label (repo):" "$h_src"
    printf '  %-24s %s\n' "$label (sistem):" "$h_dst"
    if [[ "$h_src" != "TIDAK_ADA" && "$h_src" == "$h_dst" ]]; then
        printf '  [OK]   %s sinkron dengan sistem\n' "$label"
    else
        printf '  [WARN] %s BERBEDA dengan sistem\n' "$label"
    fi
}

echo "=== 1. Sinkronisasi File Face Manager & Howdy ==="
check_sync "howdy-manager-helper" "$helper_src" "$helper_dst"
check_sync "pam-biometric-route" "$route_src" "$route_dst"
check_sync "polkit policy" "$policy_src" "$policy_dst"
check_sync "howdy config.ini" "$config_src" "$config_dst"

echo "=== 2. Modul PAM Howdy ==="
if [[ -f "$pam_howdy" ]]; then
    printf '  [OK]   %s tersedia\n' "$pam_howdy"
else
    printf '  [WARN] %s tidak ditemukan\n' "$pam_howdy"
fi

echo "=== 3. Perangkat Kamera Howdy ==="
if [[ -f "$config_dst" ]]; then
    device_path=$(awk -F'=' '/^[[:space:]]*device_path[[:space:]]*=/{gsub(/^[[:space:]]+|[[:space:]]+$/, "", $2); print $2; exit}' "$config_dst")
    if [[ -n "$device_path" && -e "$device_path" ]]; then
        printf '  [OK]   Kamera tersedia: %s\n' "$device_path"
    else
        printf '  [WARN] Kamera tidak ditemukan: %s\n' "${device_path:-<kosong>}"
    fi
else
    echo "  [WARN] /etc/howdy/config.ini tidak ditemukan"
fi
