# Security-Kubuntu

Suite autentikasi biometrik terpadu (**Security Manager**) untuk Kubuntu / KDE Plasma, mencakup driver kustom `libfprint` untuk sensor sidik jari **FPC Disum (`10a5:e340`)**, integrasi **Howdy** (Face ID), pengelolaan kebijakan PAM per layanan secara atomik, integrasi SDDM/Lockscreen/Splash bergaya macOS modern, serta pembuka kunci **KWallet** berbasis sidik jari & TPM2.

## Struktur Direktori

- `security-manager/` — Aplikasi GUI terpadu **Security Manager** (PyQt5, unprivileged) & helper kebijakan PAM:
  - `security_manager.py`, `app/`, `ui/`, `backends/` — Antarmuka Dashboard, Sidik Jari (`fprintd` D-Bus), Wajah (Howdy), Kebijakan PAM, dan KWallet TPM
  - `policy-helper/` — `security-policy-helper` (Polkit `auth_admin`), `pam_generator.py` (generator PAM algoritmik + validator), dan `security-manager-recover`
  - `polkit/`, `desktop/`, `icons/`, `tests/` — Kebijakan Polkit, templat `.desktop`, ikon SVG, dan unit test PAM
- `system/` — Integrasi OS/KDE lintas-biometrik:
  - `pam/` — Konfigurasi PAM referensi (`sddm`, `kde`, `sudo`, `sudo-i`, `polkit-1`, `kwallet-fingerprint`)
  - `bin/pam-biometric-route` — Router token `__BIOMETRIC_FACE__` & fast-fail salah password
  - `kde/` — QML SDDM, KDE Lockscreen (`config.xml`, `LockScreenUi.qml`, `MainBlock.qml`), dan Splash Screen (`Splash.qml`)
  - `systemd/` — Drop-in `99-acer-e340.conf` untuk `fprintd.service`
- `scripts/` — Skrip terpadu untuk seluruh sistem:
  - `deploy.sh` — Deploy modular (`--all`, `--driver`, `--system`, `--app`, `--user`, `--dry-run`, `--rollback <ts>`) dengan backup otomatis
  - `check-sync.sh` — Audit SHA-256, `ldd`, USB, kamera, dan guard `common-auth` (`--strict` exit != 0)
- `fingerprint/` — Driver C `fpc_disum` (`kode/`, `patch/`, `alat/build.sh`, `alat/uji.sh`), utilitas `kwallet-fingerprint`, dan arsip rekayasa balik (`analisis-rea/`, `driver-windows/`)
- `face/` — Helper Howdy (`aplikasi/howdy-manager-helper`, Polkit) dan referensi `konfigurasi/howdy-config.ini`

## Perangkat Target

- **Sidik Jari**: `10a5:e340` (`FPC Sensor Controller`, driver `fpc_disum`)
- **Kamera Wajah**: Acer FHD User Facing melalui Howdy (`pam_howdy.so`)

## Build, Sinkronisasi & Deploy

### 1. Build `libfprint` & Uji Unit
```bash
./fingerprint/alat/build.sh
meson test -C fingerprint/build/libfprint
python3 -m unittest discover -s security-manager/tests -v
```

### 2. Cek Sinkronisasi Repo vs Sistem
```bash
./scripts/check-sync.sh
./scripts/check-sync.sh --strict
```

### 3. Deploy Terpadu ke Sistem & Migrasi Desktop User
```bash
sudo ./scripts/deploy.sh --all
./scripts/deploy.sh --user
```

## Menjalankan Aplikasi & Pemulihan Darurat

- **Security Manager**: jalankan `security-manager` (atau dari menu KDE) maupun `python3 security-manager/security_manager.py`.
- **Rollback snapshot deploy**: `sudo ./scripts/deploy.sh --rollback <timestamp|baseline>`
- **Pemulihan darurat PAM (dari TTY2 `Ctrl+Alt+F2`)**:
  ```bash
  sudo /usr/local/sbin/security-manager-recover
  ```
