# Security-Kubuntu

Suite autentikasi biometrik (sidik jari dan pengenalan wajah) untuk Kubuntu / KDE Plasma, mencakup driver kustom `libfprint` untuk sensor sidik jari **FPC Disum (`10a5:e340`)**, integrasi **Howdy**, konfigurasi PAM/SDDM/Lockscreen, pembuka kunci **KWallet** berbasis sidik jari & TPM, serta aplikasi pengelola GUI PyQt5.

## Struktur Direktori

- `fingerprint/` — Komponen autentikasi sidik jari (`10a5:e340`):
  - `kode/` — Sumber `libfprint` (driver `fpc_disum`) dan `fprintd`
  - `patch/` — Patch `libfprint-acer-e340.patch`
  - `aplikasi/` — GUI **Fingerprint Manager** (`sidik_jari.py`) & utilitas `kwallet-fingerprint`
  - `konfigurasi/` — Konfigurasi PAM (`kde.pam`, `sddm/sddm.pam`, `kwallet-fingerprint/`), tema SDDM/Lockscreen WhiteSur-dark, dan konfigurasi `fprintd`
  - `alat/` — Skrip `build.sh`, `deploy-sistem.sh`, `cek-sinkronisasi.sh`, `uji.sh`, serta probe USB/match
  - `analisis-rea/` & `driver-windows/` — Catatan rekayasa balik dan referensi driver Windows
  - `build/` & `pengujian/` — Artefak kompilasi dan hasil uji lokal (diabaikan Git)
- `face/` — Komponen pengenalan wajah (**Howdy**):
  - `aplikasi/` — GUI **Face Manager** (`wajah.py`), `howdy-manager-helper`, kebijakan Polkit, dan entri `.desktop`
  - `konfigurasi/` — Konfigurasi referensi `howdy-config.ini` (`/etc/howdy/config.ini`)
  - `alat/` — Skrip `cek-sinkronisasi.sh` dan `deploy-sistem.sh`
  - `pengujian/` — Catatan hasil uji lokal (diabaikan Git)

## Perangkat Target

- **Sidik Jari**: `10a5:e340` (`FPC Sensor Controller`, driver `fpc_disum`)
- **Kamera Wajah**: Acer FHD User Facing (`/dev/v4l/by-id/usb-SunplusIT_Inc_ACER_FHD_User_Facing_01.00.00-video-index0`) melalui Howdy (`pam_howdy.so`)

## Build, Sinkronisasi & Deploy

### 1. Build `libfprint` & Probe (`fingerprint/`)
```bash
./fingerprint/alat/build.sh
meson test -C fingerprint/build/libfprint
```

### 2. Cek Sinkronisasi Repo vs Sistem
```bash
./fingerprint/alat/cek-sinkronisasi.sh
./face/alat/cek-sinkronisasi.sh
```

### 3. Deploy ke Sistem
```bash
sudo ./fingerprint/alat/deploy-sistem.sh
sudo ./face/alat/deploy-sistem.sh
```

## Pengujian & Aplikasi Pengelola

- **Daftar & uji probe sensor sidik jari**:
  ```bash
  ./fingerprint/alat/uji.sh daftar-jari
  ```
- **Aplikasi GUI**:
  - Fingerprint Manager: `python3 fingerprint/aplikasi/sidik_jari.py`
  - Face Manager: `python3 face/aplikasi/wajah.py`
