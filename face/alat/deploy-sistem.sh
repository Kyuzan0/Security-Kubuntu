#!/usr/bin/env bash
set -euo pipefail

if (( EUID != 0 )); then
    echo "Jalankan skrip ini dengan sudo: sudo $0" >&2
    exit 1
fi

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

helper_src="$project_dir/aplikasi/howdy-manager-helper"
route_src="$project_dir/aplikasi/pam-biometric-route"
policy_src="$project_dir/aplikasi/id.local.howdy-manager.policy"
config_src="$project_dir/konfigurasi/howdy-config.ini"

for src in "$helper_src" "$route_src" "$policy_src" "$config_src"; do
    if [[ ! -f "$src" ]]; then
        echo "File sumber tidak ditemukan: $src" >&2
        exit 1
    fi
done

install -Dm755 "$helper_src" /usr/local/libexec/howdy-manager-helper
install -Dm755 "$route_src" /usr/local/libexec/pam-biometric-route
install -Dm644 "$policy_src" /usr/share/polkit-1/actions/id.local.howdy-manager.policy
install -Dm644 "$config_src" /etc/howdy/config.ini

echo "Deploy face/ selesai. Menjalankan audit sinkronisasi:"
"$project_dir/alat/cek-sinkronisasi.sh"
