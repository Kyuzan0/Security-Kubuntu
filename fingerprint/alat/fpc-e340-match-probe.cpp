#include <array>
#include <cstdio>
#include <opencv2/imgproc.hpp>
#include "fprint.h"
#include "sigfm.h"

constexpr size_t sample_count = 4;
constexpr std::array names{
    "asli", "kontras", "kubik-2x", "kontras-kubik-2x",
    "tetangga-terdekat-2x", "kontras-tetangga-terdekat-2x", "susunan-kolom"
};

static void cue_sample(FpDevice *, guint actual, gpointer user_data)
{
    auto number = *static_cast<unsigned *>(user_data);
    if (actual != 4)
        return;
    const char *instruction = number < sample_count
        ? "Jari yang sama. Tahan 2 detik lalu angkat."
        : "Gunakan jari BERBEDA. Tahan 2 detik lalu angkat.";
    g_autofree gchar *title = g_strdup_printf("Uji Acer e340 %u/%zu", number, sample_count);
    printf("Siap %u/%zu. %s\n", number, sample_count, instruction);
    fflush(stdout);
    const gchar *args[] = {"notify-send", "-u", "critical", "-t", "5000", title, instruction, nullptr};
    g_spawn_async(nullptr, const_cast<gchar **>(args), nullptr, G_SPAWN_SEARCH_PATH,
                  nullptr, nullptr, nullptr, nullptr);
}

static bool sample_features(FpImage *image, unsigned number,
                            std::array<SigfmImgInfo *, names.size()> &features, cv::Mat &ridges)
{
    const auto width = fp_image_get_width(image);
    const auto height = fp_image_get_height(image);
    gsize length = 0;
    const auto *data = fp_image_get_data(image, &length);
    if (width != 64 || height != 176 || length != width * height || data == nullptr)
        return false;

    const cv::Mat original(height, width, CV_8UC1, const_cast<guchar *>(data));
    std::array<cv::Mat, names.size()> variants;
    variants[0] = original;
    cv::createCLAHE(2.0, cv::Size(4, 8))->apply(original, variants[1]);
    cv::resize(original, variants[2], {}, 2.0, 2.0, cv::INTER_CUBIC);
    cv::resize(variants[1], variants[3], {}, 2.0, 2.0, cv::INTER_CUBIC);
    cv::resize(original, variants[4], {}, 2.0, 2.0, cv::INTER_NEAREST);
    cv::resize(variants[1], variants[5], {}, 2.0, 2.0, cv::INTER_NEAREST);
    cv::transpose(original.reshape(1, width), variants[6]);

    cv::Mat smooth;
    original.convertTo(ridges, CV_32F);
    cv::GaussianBlur(ridges, smooth, {}, 3.5);
    ridges -= smooth;

    for (size_t i = 0; i < variants.size(); ++i) {
        const auto &candidate = variants[i];
        features[i] = sigfm_extract(candidate.ptr<SigfmPix>(), candidate.cols, candidate.rows);
        if (!features[i])
            return false;
        printf("Sampel %u, %s, jumlah fitur %d\n",
               number, names[i], sigfm_keypoints_count(features[i]));
    }
    return true;
}

int main()
{
    cv::setNumThreads(1);
    g_autoptr(FpContext) context = fp_context_new();
    g_autoptr(GError) error = nullptr;
    fp_context_enumerate(context);
    auto *devices = fp_context_get_devices(context);
    if (devices->len != 1) {
        fputs("Uji memerlukan tepat satu sensor yang dikenali build ini.\n", stderr);
        return 1;
    }
    auto *sensor = FP_DEVICE(g_ptr_array_index(devices, 0));
    if (g_strcmp0(fp_device_get_driver(sensor), "fpc_disum") != 0)
        return 1;
    if (!fp_device_open_sync(sensor, nullptr, &error)) {
        fprintf(stderr, "Gagal membuka sensor: %s\n", error->message);
        return 1;
    }

    unsigned number = 1;
    const auto cue = g_signal_connect(sensor, "arm-complete", G_CALLBACK(cue_sample), &number);
    std::array<std::array<SigfmImgInfo *, names.size()>, sample_count> features{};
    std::array<cv::Mat, sample_count> ridges;
    bool collected = true;
    unsigned retries = 0;
    for (; number <= sample_count;) {
        g_autoptr(FpImage) image = fp_device_capture_sync(sensor, TRUE, nullptr, &error);
        if (!image && g_error_matches(error, FP_DEVICE_RETRY, FP_DEVICE_RETRY_GENERAL) && retries < 2) {
            ++retries;
            printf("Sampel %u perlu diulang. Angkat jari dan tunggu aba-aba berikutnya.\n", number);
            g_clear_error(&error);
            g_usleep(2500000);
            continue;
        }
        if (!image || !sample_features(image, number, features[number - 1], ridges[number - 1])) {
            fprintf(stderr, "Sampel %u gagal: %s\n", number, error ? error->message : "dimensi atau fitur tidak sesuai");
            g_clear_error(&error);
            collected = false;
            break;
        }
        ++number;
        retries = 0;
        g_usleep(2500000);
    }
    g_signal_handler_disconnect(sensor, cue);
    const bool closed = fp_device_close_sync(sensor, nullptr, &error);
    if (!closed)
        fprintf(stderr, "Gagal menutup sesi sensor: %s\n", error->message);

    const auto count = collected ? sample_count : number - 1;
    for (size_t j = 0; j < count; ++j) {
        for (size_t k = j + 1; k < count; ++k) {
            cv::Mat correlation;
            cv::matchTemplate(ridges[k], ridges[j](cv::Rect(10, 32, 44, 112)),
                              correlation, cv::TM_CCOEFF_NORMED);
            double peak = 0;
            cv::Point where;
            cv::minMaxLoc(correlation, nullptr, &peak, nullptr, &where);
            printf("Korelasi guratan %zu/%zu (%s): %.3f, geser=%d,%d\n", j + 1, k + 1,
                   k == sample_count - 1 ? "berbeda" : "sama", peak, where.x - 10, where.y - 32);
        }
    }
    for (size_t i = 0; i < names.size(); ++i) {
        if (count)
            printf("%s, kontrol pembanding identik: skor=%d\n", names[i],
                   sigfm_match_score(features[0][i], features[0][i]));
        for (size_t j = 0; j < count; ++j) {
            for (size_t k = j + 1; k < count; ++k) {
                int dx = 0, dy = 0;
                int overlap = sigfm_relative_offset(features[j][i], features[k][i], &dx, &dy);
                printf("%s, pasangan %zu/%zu (%s): overlap=%d, geser=%d,%d, skor=%d/%d\n",
                       names[i], j + 1, k + 1, k == sample_count - 1 ? "berbeda" : "sama",
                       overlap, dx, dy, sigfm_match_score(features[j][i], features[k][i]),
                       sigfm_match_score(features[k][i], features[j][i]));
            }
        }
    }
    for (const auto &sample : features)
        for (auto *feature : sample)
            sigfm_free_info(feature);
    return collected && closed ? 0 : 1;
}
