from pathlib import Path
root = Path('/home/sfg14/fpc-e340-kubuntu/libfprint')
driver = 'libfprint/drivers/fpc_disum/'
def edit(name, changes):
    path = root / name
    text = path.read_text()
    for old, new in changes:
        if old not in text:
            raise RuntimeError(f'{name}: missing {old!r}')
        text = text.replace(old, new)
    path.write_text(text)

edit(driver+'fpc_disum_proto.h', [
    ('#define FPC_DISUM_IMAGE_PIXEL_OFFSET 24', '#define FPC_DISUM_IMAGE_PIXEL_OFFSET 24\n#define FPC_DISUM_E340_IMAGE_WIDTH 64\n#define FPC_DISUM_E340_IMAGE_HEIGHT 176\n#define FPC_DISUM_E340_IMAGE_PIXELS (FPC_DISUM_E340_IMAGE_WIDTH * FPC_DISUM_E340_IMAGE_HEIGHT)'),
    ('  const guint8 *payload; /* borrowed; only valid during the callback */', '  const guint8 *payload; /* borrowed; only valid during the callback */\n  gboolean e340;'),
    ('  FpcDisumStream stream;\n', '  FpcDisumStream stream;\n  gboolean e340;\n'),
    ('BE)\n *\n * The length', 'BE) on 9201. Acer E340 outer event headers are little-endian.\n *\n * The length'),
])
edit(driver+'fpc_disum_proto.c', [
    ('''/* Frames are big-endian on the wire; do not use the host-endian conversion
 * macros. */
static guint32
read_be32 (const guint8 *data)
{
  return ((guint32)data[0] << 24) | ((guint32)data[1] << 16) | ((guint32)data[2] << 8)
         | ((guint32)data[3]);
}''', '''static guint32
read_frame_word (const guint8 *data, gboolean little_endian)
{
  guint32 value;

  memcpy (&value, data, sizeof value);
  return little_endian ? GUINT32_FROM_LE (value) : GUINT32_FROM_BE (value);
}'''),
    ('#include "fpc_disum_proto.h"', '#include "fpc_disum_proto.h"\n\n#include <string.h>'),
    ('  parser->stream = FPC_DISUM_STREAM_EVENT;', '  parser->stream = FPC_DISUM_STREAM_EVENT;\n  parser->e340 = FALSE;'),
    ('read_be32 (parser->buffer->data + FPC_DISUM_FRAME_LENGTH_OFFSET)', 'read_frame_word (parser->buffer->data + FPC_DISUM_FRAME_LENGTH_OFFSET, parser->e340)'),
    ('read_be32 (parser->buffer->data)', 'read_frame_word (parser->buffer->data, parser->e340)'),
    ('read_be32 (parser->buffer->data + 8)', 'read_frame_word (parser->buffer->data + 8, parser->e340)'),
    ('      frame.payload_len =', '      frame.e340 = parser->e340;\n      frame.payload_len ='),
    ('  return frame->code == FPC_DISUM_IMAGE_CODE && frame->total_len == FPC_DISUM_IMAGE_TOTAL_LEN;', '''  const gsize pixels = frame->e340 ? FPC_DISUM_E340_IMAGE_PIXELS : FPC_DISUM_IMAGE_PIXELS;

  return frame->code == FPC_DISUM_IMAGE_CODE
         && frame->total_len == FPC_DISUM_IMAGE_PIXEL_OFFSET + pixels;'''),
    ('''  /* The 24 B prefix (message header plus inner header) must close exactly. */
  if ((gsize)FPC_DISUM_IMAGE_PIXEL_OFFSET + FPC_DISUM_IMAGE_PIXELS != (gsize)frame->total_len)
    return FALSE;

  image->width = FPC_DISUM_IMAGE_WIDTH;
  image->height = FPC_DISUM_IMAGE_HEIGHT;
  image->stride = FPC_DISUM_IMAGE_STRIDE;
  image->pixel_len = FPC_DISUM_IMAGE_PIXELS;''', '''  image->width = frame->e340 ? FPC_DISUM_E340_IMAGE_WIDTH : FPC_DISUM_IMAGE_WIDTH;
  image->height = frame->e340 ? FPC_DISUM_E340_IMAGE_HEIGHT : FPC_DISUM_IMAGE_HEIGHT;
  image->stride = image->width;
  image->pixel_len = (gsize)image->width * image->height;'''),
])
edit(driver+'fpc_disum_transport.h', [
    ('struct _FpcDisumTransport\n{', '''#define FPC_DISUM_E340_PID 0xe340
#define FPC_DISUM_E340_RELEASE 0x2327

struct _FpcDisumTransport
{
  gboolean e340;'''),
    ('One bulk IN read from EP 0x82.', 'One read from the model-specific bulk IN endpoint.'),
])
edit(driver+'fpc_disum_usb.c', [
    ('#define FPC_DISUM_USB_BULK_IN_EP 0x82', '#define FPC_DISUM_USB_BULK_IN_EP 0x82\n#define FPC_DISUM_E340_BULK_IN_EP 0x81'),
    ('  op->request = FPC_DISUM_USB_BULK_IN_EP;', '  op->request = transport->e340 ? FPC_DISUM_E340_BULK_IN_EP : FPC_DISUM_USB_BULK_IN_EP;'),
    ('priv->handle, FPC_DISUM_USB_BULK_IN_EP, op->buffer,', 'priv->handle, op->request, op->buffer,'),
    ('ms)", FPC_DISUM_USB_BULK_IN_EP,', 'ms)", op->request,'),
    ('  self->parent.control_out = fpc_disum_usb_control_out;', '  self->parent.e340 = g_usb_device_get_pid (usb) == FPC_DISUM_E340_PID;\n  self->parent.control_out = fpc_disum_usb_control_out;'),
])
edit(driver+'fpc_disum_session.c', [
    ('          &self->application, FPC_DISUM_STREAM_APPLICATION, on_application_frame, self);', '''          &self->application, FPC_DISUM_STREAM_APPLICATION, on_application_frame, self);
      self->events.e340 = self->transport->e340;
      self->application.e340 = self->transport->e340;'''),
    ('  copy.code = frame->code;', '  copy.e340 = frame->e340;\n  copy.code = frame->code;'),
    ('''      &self->application, FPC_DISUM_STREAM_APPLICATION, on_application_frame, self);

  return self;''', '''      &self->application, FPC_DISUM_STREAM_APPLICATION, on_application_frame, self);
  self->events.e340 = transport->e340;
  self->application.e340 = transport->e340;

  return self;'''),
])
edit(driver+'fpc_disum.c', [
    ('    g_autoptr (FpImage) image = fp_image_new (FPC_DISUM_IMAGE_WIDTH, FPC_DISUM_IMAGE_HEIGHT);', '''    guint width = self->transport->e340 ? FPC_DISUM_E340_IMAGE_WIDTH : FPC_DISUM_IMAGE_WIDTH;
    guint height = self->transport->e340 ? FPC_DISUM_E340_IMAGE_HEIGHT : FPC_DISUM_IMAGE_HEIGHT;
    g_autoptr (FpImage) image = fp_image_new (width, height);'''),
    ('    if (image == NULL)', '    if (image == NULL || result->image_len != (gsize)width * height)'),
    ('"The captured image could not be allocated"', '"The capture did not match the sensor image dimensions"'),
    ('  if (g_usb_device_get_release (usb_device) != FPC_DISUM_BCD_DEVICE)', '''  guint16 release = g_usb_device_get_pid (usb_device) == FPC_DISUM_E340_PID
                      ? FPC_DISUM_E340_RELEASE : FPC_DISUM_BCD_DEVICE;

  if (g_usb_device_get_release (usb_device) != release)'''),
    ('  { .vid = 0, .pid = 0, .driver_data = 0 },', '  { .vid = FPC_DISUM_VID, .pid = FPC_DISUM_E340_PID },\n  { .vid = 0, .pid = 0, .driver_data = 0 },'),
    ('''  /* SPEC §5: the reviewed geometry; the physical orientation is a convention and
   * the plane is never rotated, transposed or flipped. */
  img_class->img_width = FPC_DISUM_IMAGE_WIDTH;
  img_class->img_height = FPC_DISUM_IMAGE_HEIGHT;''', ''),
])
