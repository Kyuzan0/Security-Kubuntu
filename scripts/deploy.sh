#!/usr/bin/env bash
set -euo pipefail

root_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
backup_root="/var/backups/security-kubuntu"

usage() {
    cat <<'EOF'
Penggunaan:
  sudo ./scripts/deploy.sh [--all|--driver|--system|--app] [--dry-run]
  ./scripts/deploy.sh --user [--dry-run]
  sudo ./scripts/deploy.sh --rollback <timestamp|baseline>

Opsi:
  --all              Pasang driver, system (PAM/QML/Howdy/KWallet), dan Security Manager app (default jika root)
  --driver           Pasang libfprint-2.so.2, fprintd (jika ada), dan 99-acer-e340.conf lalu restart fprintd
  --system           Pasang PAM, pam-biometric-route, SDDM/Lockscreen/Splash QML, Howdy, dan KWallet
  --app              Pasang security-policy-helper, security-manager-recover, launcher, ikon, dan .desktop sistem
  --user             Bersihkan .desktop lama di ~/.local/share/applications/ dan segarkan cache menu KDE
  --dry-run          Tampilkan rencana instalasi tanpa mengubah berkas sistem
  --rollback <ts>    Pulihkan berkas sistem dari /var/backups/security-kubuntu/<ts>
  -h, --help         Tampilkan bantuan ini
EOF
}

mode_driver=0
mode_system=0
mode_app=0
mode_user=0
dry_run=0
rollback_target=""

if [[ $# -eq 0 ]]; then
    mode_driver=1
    mode_system=1
    mode_app=1
fi

while [[ $# -gt 0 ]]; do
    case "$1" in
        --all) mode_driver=1; mode_system=1; mode_app=1 ;;
        --driver) mode_driver=1 ;;
        --system) mode_system=1 ;;
        --app) mode_app=1 ;;
        --user) mode_user=1 ;;
        --dry-run) dry_run=1 ;;
        --rollback)
            shift
            rollback_target=${1:-}
            if [[ ! "$rollback_target" =~ ^(baseline|[0-9]{8}-[0-9]{6})$ ]]; then
                echo "Error: nama snapshot rollback tidak valid: ${rollback_target:-<kosong>}" >&2
                exit 1
            fi
            ;;
        -h|--help) usage; exit 0 ;;
        *)
            echo "Opsi tidak dikenal: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
    shift
done

need_root=0
if (( mode_driver || mode_system || mode_app )) || [[ -n "$rollback_target" ]]; then
    need_root=1
fi

if (( need_root && ! dry_run && EUID != 0 )); then
    echo "Jalankan dengan sudo untuk opsi sistem/root: sudo $0 $*" >&2
    exit 1
fi

run_cmd() {
    if (( dry_run )); then
        printf '[dry-run] %s\n' "$*"
    else
        "$@"
    fi
}

install_file() {
    local mode=$1
    local src=$2
    local dst=$3
    if [[ ! -f "$src" ]]; then
        echo "File sumber tidak ditemukan: $src" >&2
        exit 1
    fi
    run_cmd install "-Dm${mode}" "$src" "$dst"
}

backup_system_files() {
    local ts
    ts=$(date +%Y%m%d-%H%M%S)
    local snap_dir="$backup_root/$ts"
    local targets=(
        /etc/pam.d/sddm
        /etc/pam.d/kde
        /etc/pam.d/sudo
        /etc/pam.d/sudo-i
        /etc/pam.d/polkit-1
        /etc/pam.d/kwallet-fingerprint
        /etc/howdy/config.ini
        /usr/local/libexec/pam-biometric-route
        /usr/local/libexec/howdy-manager-helper
        /usr/local/libexec/kwallet-fingerprint
        /usr/local/libexec/kwallet-fingerprint-gui
        /usr/local/libexec/security-policy-helper
        /usr/local/lib/fprintd-acer-e340/libfprint-2.so.2
        /usr/local/lib/fprintd-acer-e340/fprintd
        /etc/systemd/system/fprintd.service.d/99-acer-e340.conf
        /usr/share/sddm/themes/WhiteSur-dark/Login.qml
        /usr/share/sddm/themes/WhiteSur-dark/components/Clock.qml
        /usr/share/sddm/themes/WhiteSur-dark/components/SessionManagementScreen.qml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/lockscreen/LockScreenUi.qml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/lockscreen/MainBlock.qml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/lockscreen/config.xml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/components/Clock.qml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/components/SessionManagementScreen.qml
        /usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents/splash/Splash.qml
    )
    if (( dry_run )); then
        echo "[dry-run] Backup berkas eksisting ke $snap_dir"
        return 0
    fi
    mkdir -p "$snap_dir"
    local path rel
    for path in "${targets[@]}"; do
        if [[ -f "$path" ]]; then
            rel=${path#/}
            mkdir -p "$snap_dir/$(dirname -- "$rel")"
            cp -a "$path" "$snap_dir/$rel"
        fi
    done
    if [[ ! -d "$backup_root/baseline" ]]; then
        cp -a "$snap_dir" "$backup_root/baseline"
    fi
    echo "Backup sistem tersimpan di: $snap_dir"
}

do_rollback() {
    local snap_dir="$backup_root/$rollback_target"
    if [[ -L "$snap_dir" || ! -d "$snap_dir" ]]; then
        echo "Snapshot tidak ditemukan atau tidak valid: $snap_dir" >&2
        exit 1
    fi
    echo "Memulihkan snapshot dari: $snap_dir"
    local src rel dst
    while IFS= read -r -d '' src; do
        rel=${src#"$snap_dir"/}
        dst="/$rel"
        run_cmd mkdir -p "$(dirname -- "$dst")"
        run_cmd cp -a "$src" "$dst"
    done < <(find "$snap_dir" -type f -print0)
    run_cmd systemctl daemon-reload
    run_cmd systemctl restart fprintd.service || true
    echo "Rollback selesai."
}

if [[ -n "$rollback_target" ]]; then
    do_rollback
    exit 0
fi

if (( mode_driver || mode_system || mode_app )); then
    backup_system_files
fi

if (( mode_driver )); then
    echo "=== Deploy Driver & fprintd ==="
    install_file 644 "$root_dir/fingerprint/build/libfprint-sistem/libfprint/libfprint-2.so.2.0.0" /usr/local/lib/fprintd-acer-e340/libfprint-2.so.2
    if [[ -f "$root_dir/fingerprint/build/fprintd/src/fprintd" ]]; then
        install_file 755 "$root_dir/fingerprint/build/fprintd/src/fprintd" /usr/local/lib/fprintd-acer-e340/fprintd
    fi
    install_file 644 "$root_dir/system/systemd/99-acer-e340.conf" /etc/systemd/system/fprintd.service.d/99-acer-e340.conf
fi

if (( mode_system )); then
    echo "=== Deploy System PAM, QML, Howdy & KWallet ==="
    install_file 755 "$root_dir/system/bin/pam-biometric-route" /usr/local/libexec/pam-biometric-route
    install_file 644 "$root_dir/system/pam/sddm" /etc/pam.d/sddm
    install_file 644 "$root_dir/system/pam/kde" /etc/pam.d/kde
    install_file 644 "$root_dir/system/pam/sudo" /etc/pam.d/sudo
    install_file 644 "$root_dir/system/pam/sudo-i" /etc/pam.d/sudo-i
    install_file 644 "$root_dir/system/pam/polkit-1" /etc/pam.d/polkit-1
    install_file 644 "$root_dir/system/pam/kwallet-fingerprint" /etc/pam.d/kwallet-fingerprint

    install_file 644 "$root_dir/system/kde/sddm/Login.qml" /usr/share/sddm/themes/WhiteSur-dark/Login.qml
    install_file 644 "$root_dir/system/kde/sddm/Clock.qml" /usr/share/sddm/themes/WhiteSur-dark/components/Clock.qml
    install_file 644 "$root_dir/system/kde/sddm/SessionManagementScreen.qml" /usr/share/sddm/themes/WhiteSur-dark/components/SessionManagementScreen.qml

    lnf_dir="/usr/share/plasma/look-and-feel/com.github.vinceliuice.WhiteSur-dark/contents"
    install_file 644 "$root_dir/system/kde/lockscreen/LockScreenUi.qml" "$lnf_dir/lockscreen/LockScreenUi.qml"
    install_file 644 "$root_dir/system/kde/lockscreen/MainBlock.qml" "$lnf_dir/lockscreen/MainBlock.qml"
    install_file 644 "$root_dir/system/kde/lockscreen/config.xml" "$lnf_dir/lockscreen/config.xml"
    install_file 644 "$root_dir/system/kde/sddm/Clock.qml" "$lnf_dir/components/Clock.qml"
    install_file 644 "$root_dir/system/kde/sddm/SessionManagementScreen.qml" "$lnf_dir/components/SessionManagementScreen.qml"
    install_file 644 "$root_dir/system/kde/splash/Splash.qml" "$lnf_dir/splash/Splash.qml"

    install_file 755 "$root_dir/face/aplikasi/howdy-manager-helper" /usr/local/libexec/howdy-manager-helper
    install_file 644 "$root_dir/face/aplikasi/id.local.howdy-manager.policy" /usr/share/polkit-1/actions/id.local.howdy-manager.policy
    install_file 644 "$root_dir/face/konfigurasi/howdy-config.ini" /etc/howdy/config.ini

    install_file 755 "$root_dir/fingerprint/aplikasi/kwallet-fingerprint/kwallet-fingerprint" /usr/local/libexec/kwallet-fingerprint
    install_file 755 "$root_dir/fingerprint/aplikasi/kwallet-fingerprint/kwallet-fingerprint-gui" /usr/local/libexec/kwallet-fingerprint-gui
    install_file 644 "$root_dir/fingerprint/konfigurasi/kwallet-fingerprint/org.local.kwallet-fingerprint.policy" /usr/share/polkit-1/actions/org.local.kwallet-fingerprint.policy
fi

if (( mode_app )); then
    echo "=== Deploy Security Manager App & Policy Helper ==="
    install_file 644 "$root_dir/security-manager/policy-helper/pam_generator.py" /usr/local/libexec/pam_generator.py
    install_file 755 "$root_dir/security-manager/policy-helper/security-policy-helper" /usr/local/libexec/security-policy-helper
    install_file 755 "$root_dir/security-manager/policy-helper/security-manager-recover" /usr/local/sbin/security-manager-recover
    install_file 644 "$root_dir/security-manager/polkit/id.local.security-policy.policy" /usr/share/polkit-1/actions/id.local.security-policy.policy
    install_file 644 "$root_dir/security-manager/icons/id.local.security-manager.svg" /usr/share/icons/hicolor/scalable/apps/id.local.security-manager.svg

    if (( dry_run )); then
        echo "[dry-run] Salin paket aplikasi ke /usr/local/lib/security-manager/"
        echo "[dry-run] Tulis /usr/local/bin/security-manager -> /usr/local/lib/security-manager/security_manager.py"
        echo "[dry-run] Render /usr/share/applications/id.local.security-manager.desktop"
    else
        app_dst="/usr/local/lib/security-manager"
        rm -rf "$app_dst"
        mkdir -p "$app_dst/app" "$app_dst/ui" "$app_dst/backends" "$app_dst/policy-helper" "$app_dst/icons"
        install -Dm755 "$root_dir/security-manager/security_manager.py" "$app_dst/security_manager.py"
        install -Dm644 "$root_dir/security-manager/app/"*.py "$app_dst/app/"
        install -Dm644 "$root_dir/security-manager/ui/"*.py "$app_dst/ui/"
        install -Dm644 "$root_dir/security-manager/backends/"*.py "$app_dst/backends/"
        install -Dm644 "$root_dir/fingerprint/aplikasi/fprint_backend.py" "$app_dst/backends/fprint_backend.py"
        install -Dm644 "$root_dir/fingerprint/aplikasi/finger_names.py" "$app_dst/backends/finger_names.py"
        install -Dm644 "$root_dir/security-manager/policy-helper/pam_generator.py" "$app_dst/policy-helper/pam_generator.py"
        install -Dm644 "$root_dir/security-manager/icons/id.local.security-manager.svg" "$app_dst/icons/id.local.security-manager.svg"
        install -Dm644 "$root_dir/security-manager/icons/check.svg" "$app_dst/icons/check.svg"

        cat > /usr/local/bin/security-manager <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/security-manager/security_manager.py "$@"
EOF
        chmod 755 /usr/local/bin/security-manager
        sed "s|@EXEC@|/usr/local/bin/security-manager|g" \
            "$root_dir/security-manager/desktop/id.local.security-manager.desktop.in" \
            > /usr/share/applications/id.local.security-manager.desktop
        chmod 644 /usr/share/applications/id.local.security-manager.desktop
        command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true
        command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
    fi
fi

if (( mode_driver )); then
    run_cmd systemctl daemon-reload
    run_cmd systemctl restart fprintd.service
fi

if (( mode_user )); then
    echo "=== Migrasi Entri Desktop User ==="
    user_apps="$HOME/.local/share/applications"
    user_backup="$HOME/.local/state/security-kubuntu/legacy-desktop-$(date +%Y%m%d-%H%M%S)"
    for legacy in id.local.howdy-manager.desktop id.local.pengelola-sidik-jari.desktop; do
        if [[ -f "$user_apps/$legacy" ]]; then
            if (( dry_run )); then
                echo "[dry-run] Pindahkan $user_apps/$legacy -> $user_backup/"
            else
                mkdir -p "$user_backup"
                mv "$user_apps/$legacy" "$user_backup/$legacy"
            fi
        fi
    done
    if (( ! dry_run )); then
        command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$user_apps" || true
        command -v kbuildsycoca5 >/dev/null 2>&1 && kbuildsycoca5 --noincremental >/dev/null 2>&1 || true
    fi
fi

if (( ! dry_run )) && (( mode_driver || mode_system || mode_app )); then
    echo "Deploy selesai. Menjalankan audit sinkronisasi:"
    "$root_dir/scripts/check-sync.sh" || true
fi
