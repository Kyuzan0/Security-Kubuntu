#!/usr/bin/env bash
set -uo pipefail

root_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
strict=0
if [[ "${1:-}" == "--strict" ]]; then
    strict=1
fi

warnings=0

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
    if [[ "$h_src" != "TIDAK_ADA" && "$h_src" == "$h_dst" ]]; then
        printf '  [OK]   %-34s %s\n' "$label" "$h_dst"
    else
        printf '  [WARN] %-34s repo=%s sistem=%s\n' "$label" "${h_src:0:12}" "${h_dst:0:12}"
        warnings=$((warnings + 1))
    fi
}

check_exists() {
    local label=$1
    local path=$2
    if [[ -e "$path" ]]; then
        printf '  [OK]   %s (%s)\n' "$label" "$path"
    else
        printf '  [WARN] %s tidak ditemukan (%s)\n' "$label" "$path"
        warnings=$((warnings + 1))
    fi
}

echo "=== 1. Patch, Driver & Daemon Sidik Jari ==="
patch_file="$root_dir/fingerprint/patch/libfprint-acer-e340.patch"
libfprint_src="$root_dir/fingerprint/kode/libfprint"
if [[ -f "$patch_file" && -d "$libfprint_src/.git" ]]; then
    if git -C "$libfprint_src" apply --reverse --check "$patch_file" >/dev/null 2>&1; then
        echo "  [OK]   patch/libfprint-acer-e340.patch sinkron dengan kode/libfprint"
    else
        echo "  [WARN] patch/libfprint-acer-e340.patch tidak dapat di-reverse-apply ke kode/libfprint"
        warnings=$((warnings + 1))
    fi
fi
check_sync "libfprint-2.so.2" "$root_dir/fingerprint/build/libfprint-sistem/libfprint/libfprint-2.so.2.0.0" /usr/local/lib/fprintd-acer-e340/libfprint-2.so.2
if [[ -f "$root_dir/fingerprint/build/fprintd/src/fprintd" ]]; then
    check_sync "fprintd" "$root_dir/fingerprint/build/fprintd/src/fprintd" /usr/local/lib/fprintd-acer-e340/fprintd
fi
check_sync "systemd 99-acer-e340.conf" "$root_dir/system/systemd/99-acer-e340.conf" /etc/systemd/system/fprintd.service.d/99-acer-e340.conf

for bin in /usr/local/lib/fprintd-acer-e340/libfprint-2.so.2 /usr/local/lib/fprintd-acer-e340/fprintd; do
    if [[ -f "$bin" ]] && ldd "$bin" | grep -q "not found"; then
        echo "  [WARN] Dependensi shared library hilang pada $bin"
        warnings=$((warnings + 1))
    elif [[ -f "$bin" ]]; then
        echo "  [OK]   ldd $bin"
    fi
done

if lsusb -d 10a5:e340 >/dev/null 2>&1; then
    echo "  [OK]   USB 10a5:e340 terdeteksi"
else
    echo "  [WARN] USB 10a5:e340 tidak terdeteksi"
    warnings=$((warnings + 1))
fi

echo "=== 2. PAM, Biometric Route & common-auth Guard ==="
check_sync "pam-biometric-route" "$root_dir/system/bin/pam-biometric-route" /usr/local/libexec/pam-biometric-route
for svc in sddm kde sudo sudo-i polkit-1 kwallet-fingerprint; do
    check_exists "pam.d/$svc" "/etc/pam.d/$svc"
done
if ! python3 - "$root_dir/security-manager/policy-helper" <<'PY'
import pathlib, sys
sys.path.insert(0, sys.argv[1])
import pam_generator as pg
bad = []
for svc in pg.SERVICES:
    p = pathlib.Path("/etc/pam.d") / svc
    if p.is_file():
        errs = pg.validate_pam_stack(svc, p.read_text(encoding="utf-8", errors="replace"))
        bad.extend(errs)
if bad:
    for err in bad:
        print(f"  [WARN] Validasi PAM: {err}")
    sys.exit(1)
PY
then
    warnings=$((warnings + 1))
else
    echo "  [OK]   Validasi invarian PAM (/etc/pam.d/{sddm,kde,sudo,sudo-i,polkit-1})"
fi
if grep -qE "pam_howdy|pam_fprintd" /etc/pam.d/common-auth 2>/dev/null; then
    echo "  [WARN] /etc/pam.d/common-auth tercemar modul biometrik (harus password-only)"
    warnings=$((warnings + 1))
else
    echo "  [OK]   /etc/pam.d/common-auth bersih (password-only)"
fi

echo "=== 3. SDDM, KDE Lockscreen & Splash QML ==="
check_sync "sddm/Login.qml" "$root_dir/system/kde/sddm/Login.qml" /usr/share/sddm/themes/WhiteSur-dark/Login.qml
check_sync "sddm/Clock.qml" "$root_dir/system/kde/sddm/Clock.qml" /usr/share/sddm/themes/WhiteSur-dark/components/Clock.qml
check_sync "sddm/SessionManagementScreen.qml" "$root_dir/system/kde/sddm/SessionManagementScreen.qml" /usr/share/sddm/themes/WhiteSur-dark/components/SessionManagementScreen.qml
lnf_dir="/usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents"
check_sync "lockscreen/LockScreenUi.qml" "$root_dir/system/kde/lockscreen/LockScreenUi.qml" "$lnf_dir/lockscreen/LockScreenUi.qml"
check_sync "lockscreen/MainBlock.qml" "$root_dir/system/kde/lockscreen/MainBlock.qml" "$lnf_dir/lockscreen/MainBlock.qml"
check_sync "lockscreen/config.xml" "$root_dir/system/kde/lockscreen/config.xml" "$lnf_dir/lockscreen/config.xml"
check_sync "lnf/Clock.qml" "$root_dir/system/kde/sddm/Clock.qml" "$lnf_dir/components/Clock.qml"
check_sync "lnf/SessionManagementScreen.qml" "$root_dir/system/kde/sddm/SessionManagementScreen.qml" "$lnf_dir/components/SessionManagementScreen.qml"
check_sync "splash/Splash.qml" "$root_dir/system/kde/splash/Splash.qml" "$lnf_dir/splash/Splash.qml"

echo "=== 4. Howdy, KWallet & Security Manager ==="
check_sync "howdy-manager-helper" "$root_dir/face/aplikasi/howdy-manager-helper" /usr/local/libexec/howdy-manager-helper
check_sync "howdy policy" "$root_dir/face/aplikasi/id.local.howdy-manager.policy" /usr/share/polkit-1/actions/id.local.howdy-manager.policy
check_exists "howdy config.ini" /etc/howdy/config.ini
check_exists "pam_howdy.so" /usr/lib/security/howdy/pam_howdy.so
check_sync "kwallet-fingerprint" "$root_dir/fingerprint/aplikasi/kwallet-fingerprint/kwallet-fingerprint" /usr/local/libexec/kwallet-fingerprint
check_sync "kwallet-fingerprint-gui" "$root_dir/fingerprint/aplikasi/kwallet-fingerprint/kwallet-fingerprint-gui" /usr/local/libexec/kwallet-fingerprint-gui
check_sync "kwallet policy" "$root_dir/fingerprint/konfigurasi/kwallet-fingerprint/org.local.kwallet-fingerprint.policy" /usr/share/polkit-1/actions/org.local.kwallet-fingerprint.policy
check_sync "pam_generator.py" "$root_dir/security-manager/policy-helper/pam_generator.py" /usr/local/libexec/pam_generator.py
check_sync "security-policy-helper" "$root_dir/security-manager/policy-helper/security-policy-helper" /usr/local/libexec/security-policy-helper
check_sync "security-manager-recover" "$root_dir/security-manager/policy-helper/security-manager-recover" /usr/local/sbin/security-manager-recover
check_sync "security-policy polkit" "$root_dir/security-manager/polkit/id.local.security-policy.policy" /usr/share/polkit-1/actions/id.local.security-policy.policy
check_sync "security-manager icon" "$root_dir/security-manager/icons/id.local.security-manager.svg" /usr/share/icons/hicolor/scalable/apps/id.local.security-manager.svg
check_sync "security_manager.py" "$root_dir/security-manager/security_manager.py" /usr/local/lib/security-manager/security_manager.py
check_sync "security-manager check.svg" "$root_dir/security-manager/icons/check.svg" /usr/local/lib/security-manager/icons/check.svg
check_exists "launcher /usr/local/bin/security-manager" /usr/local/bin/security-manager
check_exists "desktop /usr/share/applications/id.local.security-manager.desktop" /usr/share/applications/id.local.security-manager.desktop

echo "Ringkasan: $warnings peringatan."
if (( strict && warnings > 0 )); then
    exit 1
fi
