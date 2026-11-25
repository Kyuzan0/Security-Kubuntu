#!/usr/bin/env bash
set -euo pipefail

if (( EUID != 0 )); then
    echo "Jalankan skrip ini dengan sudo: sudo $0" >&2
    exit 1
fi

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

libfprint_so="$project_dir/build/libfprint-sistem/libfprint/libfprint-2.so.2.0.0"
sddm_login="$project_dir/konfigurasi/sddm/Login.qml"
sddm_clock="$project_dir/konfigurasi/sddm/Clock.qml"
sddm_session="$project_dir/konfigurasi/sddm/SessionManagementScreen.qml"
lockscreen_ui="$project_dir/konfigurasi/WhiteSur-dark-LockScreenUi.qml"
lockscreen_mainblock="$project_dir/konfigurasi/lockscreen/MainBlock.qml"
splash_qml="$project_dir/konfigurasi/splash/Splash.qml"
kwallet_helper="$project_dir/aplikasi/kwallet-fingerprint/kwallet-fingerprint"
kwallet_gui="$project_dir/aplikasi/kwallet-fingerprint/kwallet-fingerprint-gui"
kwallet_pam="$project_dir/konfigurasi/kwallet-fingerprint/kwallet-fingerprint.pam"
kwallet_policy="$project_dir/konfigurasi/kwallet-fingerprint/org.local.kwallet-fingerprint.policy"
kde_pam="$project_dir/konfigurasi/kde.pam"
sddm_pam="$project_dir/konfigurasi/sddm/sddm.pam"
sudo_pam="$project_dir/konfigurasi/sudo.pam"
sudo_i_pam="$project_dir/konfigurasi/sudo-i.pam"
pam_route="$project_dir/../face/aplikasi/pam-biometric-route"

for src in "$libfprint_so" "$sddm_login" "$sddm_clock" "$sddm_session" "$lockscreen_ui" "$lockscreen_mainblock" "$splash_qml" "$kwallet_helper" "$kwallet_gui" "$kwallet_pam" "$kwallet_policy" "$kde_pam" "$sddm_pam" "$sudo_pam" "$sudo_i_pam" "$pam_route"; do
    if [[ ! -f "$src" ]]; then
        echo "File sumber tidak ditemukan: $src" >&2
        exit 1
    fi
done

install -Dm644 "$libfprint_so" /usr/local/lib/fprintd-acer-e340/libfprint-2.so.2
install -Dm644 "$sddm_login" /usr/share/sddm/themes/WhiteSur-dark/Login.qml
install -Dm644 "$sddm_clock" /usr/share/sddm/themes/WhiteSur-dark/components/Clock.qml
install -Dm644 "$sddm_session" /usr/share/sddm/themes/WhiteSur-dark/components/SessionManagementScreen.qml
install -Dm644 "$lockscreen_ui" /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/lockscreen/LockScreenUi.qml
install -Dm644 "$lockscreen_mainblock" /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/lockscreen/MainBlock.qml
install -Dm644 "$sddm_clock" /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/components/Clock.qml
install -Dm644 "$sddm_session" /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/components/SessionManagementScreen.qml
install -Dm644 "$splash_qml" /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/splash/Splash.qml
install -Dm755 "$kwallet_helper" /usr/local/libexec/kwallet-fingerprint
install -Dm755 "$kwallet_gui" /usr/local/libexec/kwallet-fingerprint-gui
install -Dm644 "$kwallet_pam" /etc/pam.d/kwallet-fingerprint
install -Dm644 "$kwallet_policy" /usr/share/polkit-1/actions/org.local.kwallet-fingerprint.policy
install -Dm644 "$kde_pam" /etc/pam.d/kde
install -Dm644 "$sddm_pam" /etc/pam.d/sddm
install -Dm644 "$sudo_pam" /etc/pam.d/sudo
install -Dm644 "$sudo_i_pam" /etc/pam.d/sudo-i
install -Dm755 "$pam_route" /usr/local/libexec/pam-biometric-route

systemctl daemon-reload
systemctl restart fprintd.service

echo "Deploy selesai. Menjalankan audit sinkronisasi:"
"$project_dir/alat/cek-sinkronisasi.sh"
