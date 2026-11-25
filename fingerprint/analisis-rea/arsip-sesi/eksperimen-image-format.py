from pathlib import Path
root = Path('/home/sfg14/fpc-e340-kubuntu/libfprint')
driver = 'libfprint/drivers/fpc_disum/'
def change(name, old, new):
    p = root / name
    s = p.read_text()
    assert s.count(old)==1, (name, old[:80])
    p.write_text(s.replace(old,new))

change(driver+'fpc_disum_proto.h',
       '#define FPC_DISUM_E340_IMAGE_WIDTH 64',
       '/* Acer E340 has a 22-byte image header after the 12-byte message header. */\n#define FPC_DISUM_E340_IMAGE_PIXEL_OFFSET 34\n#define FPC_DISUM_E340_IMAGE_WIDTH 64')
change(driver+'fpc_disum_proto.c',
       '''  return frame->code == FPC_DISUM_IMAGE_CODE
         && frame->total_len == FPC_DISUM_IMAGE_PIXEL_OFFSET + pixels;''',
       '''  const guint offset = frame->e340 ? FPC_DISUM_E340_IMAGE_PIXEL_OFFSET
                                   : FPC_DISUM_IMAGE_PIXEL_OFFSET;

  return frame->code == FPC_DISUM_IMAGE_CODE && frame->total_len == offset + pixels;''')
change(driver+'fpc_disum_proto.c',
       '  image->pixels = frame->payload + (FPC_DISUM_IMAGE_PIXEL_OFFSET - FPC_DISUM_FRAME_HEADER_LEN);',
       '''  const guint offset = frame->e340 ? FPC_DISUM_E340_IMAGE_PIXEL_OFFSET
                                   : FPC_DISUM_IMAGE_PIXEL_OFFSET;
  image->pixels = frame->payload + (offset - FPC_DISUM_FRAME_HEADER_LEN);''')
change(driver+'fpc_disum_tls.c',
       ''' * TLS-PSK channel (SPEC §8).  The host is the TLS server; only TLS 1.2 with
 * PSK-AES128-CBC-SHA256 is accepted and the identity is the reviewed one.''',
       ''' * TLS 1.2 PSK channel. The host is the server for 9201 and the client for E340.''')
change(driver+'fpc_disum_tls.c',
       '      self->established = TRUE;',
       '      g_debug ("FPC Disum negotiated %s", SSL_get_cipher (self->ssl));\n      self->established = TRUE;')
change(driver+'fpc_disum_tls.h',
       ''' * The host is the TLS server; the device is the client.  Only TLS 1.2 with
 * PSK-AES128-CBC-SHA256 is used, the PSK identity must be the reviewed one, and
 * the ServerHello carries a non-empty session id.  The channel is passive: it''',
       ''' * On 9201 the host is the TLS server and supplies a non-empty session ID.
 * On E340 the host is the TLS client. Both use TLS 1.2 and the reviewed PSK
 * identity. The channel is nonblocking: it''')
change('tools/fpc_disum_hw_probe.c',
       '/* Only geometry, byte count and the structure flag: never pixels or a digest. */',
       '''static gboolean image_structure_valid (const FpImage *image);

/* Only image metadata and aggregate statistics. */''')
change('tools/fpc_disum_hw_probe.c',
       '''      (fp_image_get_width ((FpImage *)image) == FPC_DISUM_IMAGE_WIDTH
          && fp_image_get_height ((FpImage *)image) == FPC_DISUM_IMAGE_HEIGHT
          && len == FPC_DISUM_IMAGE_PIXELS)
          ? "true"
          : "false",''',
       '''      image_structure_valid (image) ? "true" : "false",''')
change('tools/fpc_disum_hw_probe.c',
       '''  return fp_image_get_width ((FpImage *)image) == FPC_DISUM_IMAGE_WIDTH
         && fp_image_get_height ((FpImage *)image) == FPC_DISUM_IMAGE_HEIGHT
         && len == FPC_DISUM_IMAGE_PIXELS;''',
       '''  guint width = fp_image_get_width ((FpImage *)image);
  guint height = fp_image_get_height ((FpImage *)image);

  return len == (gsize)width * height
         && ((width == FPC_DISUM_IMAGE_WIDTH && height == FPC_DISUM_IMAGE_HEIGHT)
             || (width == FPC_DISUM_E340_IMAGE_WIDTH && height == FPC_DISUM_E340_IMAGE_HEIGHT));''')
change('tests/test-fpc-disum-protocol.c',
       '''int
main (int argc, char **argv)''',
       '''static void
test_e340_image_frame (void)
{
  const guint32 frame_length = FPC_DISUM_E340_IMAGE_PIXEL_OFFSET + FPC_DISUM_E340_IMAGE_PIXELS;
  g_autofree guint8 *wire = g_malloc0 (frame_length);
  g_auto (FpcDisumParser) parser = { 0 };
  Collector collector = { 0 };

  wire[0] = FPC_DISUM_IMAGE_CODE;
  wire[4] = frame_length & 0xff;
  wire[5] = frame_length >> 8;
  wire[FPC_DISUM_E340_IMAGE_PIXEL_OFFSET] = 0x42;
  collector.frames = g_ptr_array_new_with_free_func (observed_frame_free);
  collector.expected_message = wire;
  fpc_disum_parser_init (&parser, FPC_DISUM_STREAM_APPLICATION, collect_frame, &collector);
  parser.e340 = TRUE;

  g_assert_true (fpc_disum_parser_feed (&parser, wire, 32));
  g_assert_cmpuint (collector.frames->len, ==, 0);
  /* The original collector's image-byte comparison is specific to 9201. */
  collector.expected_message = NULL;
  g_assert_true (fpc_disum_parser_feed (&parser, wire + 32, frame_length - 32));
  g_assert_cmpuint (collector.frames->len, ==, 1);
  g_assert_true (collector.got_image);
  g_assert_cmpuint (collector.image.width, ==, FPC_DISUM_E340_IMAGE_WIDTH);
  g_assert_cmpuint (collector.image.height, ==, FPC_DISUM_E340_IMAGE_HEIGHT);
  g_assert_cmpuint (collector.image.pixel_len, ==, FPC_DISUM_E340_IMAGE_PIXELS);
  g_ptr_array_unref (collector.frames);
}

int
main (int argc, char **argv)''')
change('tests/test-fpc-disum-protocol.c',
       '''  g_test_add_func ("/protocol/frame-length-bounds", test_frame_length_bounds);''',
       '''  g_test_add_func ("/protocol/frame-length-bounds", test_frame_length_bounds);
  g_test_add_func ("/protocol/e340-image-frame", test_e340_image_frame);''')
