/*
 * SPDX-License-Identifier: LGPL-2.1-or-later
 */

#include "sigfm/img-info.hpp"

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

int
main (int argc, char **argv)
{
  g_test_init (&argc, &argv, NULL);
  g_test_add_func ("/sigfm/enroll/coverage", test_coverage);
  return g_test_run ();
}
