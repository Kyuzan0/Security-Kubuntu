/*
 * SPDX-License-Identifier: LGPL-2.1-or-later
 */

#include <algorithm>
#include <cmath>
#include <random>
#include "sigfm/img-info.hpp"
#include "sigfm/sigfm.h"

extern "C" {
#include "fpi-print.h"
#include "fpi-image.h"
}

static FpImage *
make_frame (int dx, int dy, bool overlap = true)
{
  g_autoptr(FpImage) image = fp_image_new (64, 176);
  auto *features = new SigfmImgInfo;

  if (overlap)
    features->descriptors = cv::Mat::eye (6, 6, CV_32F);
  else
    features->descriptors = cv::Mat::zeros (6, 6, CV_32F);
  for (int i = 0; i < 6; ++i)
    features->keypoints.emplace_back (16 + (i % 2) * 15 + dx,
                                      38 + (i / 2) * 19 + dy, 3);

  image->sigfm_info = features;
  return g_steal_pointer (&image);
}

static void
test_coverage (void)
{
  g_autoptr(FpPrint) enrolled = FP_PRINT (g_object_new (FP_TYPE_PRINT,
                                                       "driver", "fpc_disum",
                                                       "device-id", "0", NULL));
  fpi_print_set_type (enrolled, FPI_PRINT_SIGFM);

  g_autoptr(FpImage) center = make_frame (0, 0);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, center, 6, 10),
                   ==, FPI_SIGFM_COVERAGE_OK);
  g_assert_true (fpi_print_add_from_image (enrolled, center, NULL));
  g_assert_null (center->sigfm_info);

  g_autoptr(FpImage) small_shift = make_frame (0, 8);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, small_shift, 6, 6),
                   ==, FPI_SIGFM_COVERAGE_OK);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, small_shift, 6, 10),
                   ==, FPI_SIGFM_COVERAGE_DUPLICATE);

  g_autoptr(FpImage) horizontal = make_frame (6, 0);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, horizontal, 6, 10),
                   ==, FPI_SIGFM_COVERAGE_OK);

  g_autoptr(FpImage) vertical = make_frame (0, -10);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, vertical, 6, 10),
                   ==, FPI_SIGFM_COVERAGE_OK);

  g_autoptr(FpImage) unrelated = make_frame (0, 0, false);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, unrelated, 6, 10),
                   ==, FPI_SIGFM_COVERAGE_NO_OVERLAP);

  g_autoptr(FpPrint) probe = FP_PRINT (g_object_new (FP_TYPE_PRINT,
                                                    "driver", "fpc_disum",
                                                    "device-id", "0", NULL));
  fpi_print_set_type (probe, FPI_PRINT_SIGFM);
  g_assert_true (fpi_print_add_from_image (probe, vertical, NULL));
  g_assert_cmpint (fpi_print_sigfm_match (enrolled, probe, 10, NULL), ==, FPI_MATCH_SUCCESS);
}

static FpImage *
make_ridge_image (int dx, int dy, double freq, double angle_rad, unsigned seed)
{
  g_autoptr(FpImage) image = fp_image_new (64, 176);
  const double c = std::cos (angle_rad);
  const double s = std::sin (angle_rad);
  std::mt19937 rng (seed);
  std::uniform_real_distribution<double> dist_x (6.0, 58.0);
  std::uniform_real_distribution<double> dist_y (12.0, 164.0);
  std::uniform_real_distribution<double> dist_s (1.5, 3.2);

  struct Blob { double cx, cy, sx, sy, amp; };
  std::vector<Blob> blobs;
  blobs.reserve (35);
  for (int i = 0; i < 35; ++i)
    blobs.push_back ({ dist_x (rng) + dx, dist_y (rng) + dy,
                       dist_s (rng), dist_s (rng), (i % 2 == 0) ? 10.0 : -10.0 });

  for (int y = 0; y < 176; ++y)
    {
      for (int x = 0; x < 64; ++x)
        {
          double u = (x - 32 - dx) * c + (y - 88 - dy) * s;
          double v = -(x - 32 - dx) * s + (y - 88 - dy) * c;
          double val = 128.0 + 6.0 * std::sin (freq * u + 1.8 * std::sin (0.08 * v));
          for (const auto &b : blobs)
            {
              double ex = (x - b.cx);
              double ey = (y - b.cy);
              val += b.amp * std::exp (-(ex * ex / (2.0 * b.sx * b.sx)
                                         + ey * ey / (2.0 * b.sy * b.sy)));
            }
          image->data[y * 64 + x] = static_cast<guint8> (std::clamp (static_cast<int> (val), 0, 255));
        }
    }
  return g_steal_pointer (&image);
}

static void
test_low_contrast_extract_and_match (void)
{
  g_autoptr(FpImage) base = make_ridge_image (0, 0, 0.72, 0.25, 42);
  g_autoptr(FpImage) shifted = make_ridge_image (4, 6, 0.72, 0.25, 42);
  g_autoptr(FpImage) different = make_ridge_image (0, 0, 1.05, -1.25, 99);

  base->sigfm_info = sigfm_extract (base->data, 64, 176);
  shifted->sigfm_info = sigfm_extract (shifted->data, 64, 176);
  different->sigfm_info = sigfm_extract (different->data, 64, 176);

  g_assert_nonnull (base->sigfm_info);
  g_assert_nonnull (shifted->sigfm_info);
  g_assert_nonnull (different->sigfm_info);

  g_assert_cmpint (sigfm_keypoints_count (base->sigfm_info), >=, 15);
  g_assert_cmpint (sigfm_keypoints_count (shifted->sigfm_info), >=, 15);
  g_assert_cmpint (sigfm_match_score (shifted->sigfm_info, base->sigfm_info), >=, 8);
  g_assert_cmpint (sigfm_match_score (different->sigfm_info, base->sigfm_info), ==, 0);

  g_autoptr(FpPrint) enrolled = FP_PRINT (g_object_new (FP_TYPE_PRINT,
                                                       "driver", "fpc_disum",
                                                       "device-id", "0", NULL));
  fpi_print_set_type (enrolled, FPI_PRINT_SIGFM);
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, base, 3, 5), ==, FPI_SIGFM_COVERAGE_OK);
  g_assert_true (fpi_print_add_from_image (enrolled, base, NULL));
  g_assert_cmpint (fpi_print_sigfm_coverage (enrolled, shifted, 3, 5), ==, FPI_SIGFM_COVERAGE_OK);
}

int
main (int argc, char **argv)
{
  g_test_init (&argc, &argv, NULL);
  g_test_add_func ("/sigfm/enroll/coverage", test_coverage);
  g_test_add_func ("/sigfm/enroll/low-contrast", test_low_contrast_extract_and_match);
  return g_test_run ();
}
