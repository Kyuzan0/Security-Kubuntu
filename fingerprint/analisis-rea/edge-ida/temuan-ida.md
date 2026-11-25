# Sidik jari untuk autofill bawaan Microsoft Edge di Kubuntu

Edge 157.0.4341.60 yang terpasang menyimpan opsi verifikasi perangkat dengan frekuensi selalu meminta. Dalam pengujian dengan profil terisolasi, autofill bawaan tetap mengisi kata sandi sintetis tanpa meminta pemindaian melalui `fprintd`. Pola yang sama tercatat pada Stable 158.0.4370.33 dan Canary 160.0.4416.0. Saat pemeriksaan ini, `fprintd` mendeteksi satu pembaca dan tiga entri sidik jari untuk akun desktop. [Uji tiga build](../edge-158/temuan-lanjutan.txt)

| Pemeriksaan | Hasil |
| --- | --- |
| Profil Edge `Default` | `profile.master_password_auth_criteria=1` dan `profile.master_password_auth_frequency=0`. |
| REA terhadap ELF Edge 157 | 32 dependensi langsung dan 1.433 impor. Daftar dependensi langsung tidak memuat PAM atau libfprint. Pemuatan dinamis tetap mungkin melalui `dlopen`. |
| IDA Pro 9.4 terhadap `.rodata` Edge 157 | Dua nama preferensi dan `PrimaryPasswordSetting` ditemukan. Pencarian literal `net.reactivated.Fprint`, `libfprint`, `libpam.so`, `pam_start`, dan `pam_authenticate` tidak menemukan kecocokan di bagian yang dibaca. String portal Secret dan KWallet ditemukan. |
| Kebijakan Edge 158 | `ShowHomeButton` diterima sebagai kontrol. `PrimaryPasswordSetting` dan `BiometricAuthenticationBeforeFilling` dilaporkan sebagai `Unknown policy`. |

Munculnya pilihan verifikasi di antarmuka dan adanya nama kebijakan di biner hanya membuktikan bahwa build tersebut memuat pengaturan dan string terkait. Pengujian runtime menunjukkan perilaku saat kata sandi diisi. Microsoft mencantumkan Windows dan macOS untuk `PrimaryPasswordSetting` serta Android dan iOS untuk `BiometricAuthenticationBeforeFilling`. Linux tidak tercantum pada kedua kebijakan. [Kebijakan PrimaryPasswordSetting](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/primarypasswordsetting), [Kebijakan BiometricAuthenticationBeforeFilling](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/biometricauthenticationbeforefilling)

Salinan ELF analisis identik dengan biner terpasang. Database IDA yang dapat direproduksi memakai bagian data dari salinan tersebut. Analisis otomatis seluruh ELF menemui peringatan `bad try block information`, sehingga pemetaan penerima C++ belum terverifikasi. Hasil pencarian literal berlaku untuk `.rodata` yang dibaca dan tidak memperlihatkan seluruh jalur eksekusi. [Bukti statis REA dan IDA](bukti-statis.json)

Pada build Linux yang diuji, belum ada pengaturan bawaan yang membuat Edge menunggu sidik jari sebelum mengisi kata sandi. Mengubah konfigurasi PAM atau membuka KWallet dengan sidik jari tidak menambahkan pemeriksaan per pengisian pada jalur autofill Edge.
