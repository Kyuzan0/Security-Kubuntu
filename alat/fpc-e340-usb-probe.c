// Inspect the USB protocol of the Acer FPC Disum 10a5:e340 on Linux.
#include <libusb.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define FPC_VENDOR 0x10a5
#define FPC_PRODUCT 0xe340
#define FPC_FIRMWARE 0x2327
#define FPC_INTERFACE 0
#define FPC_BULK_IN 0x81
#define CONTROL_TIMEOUT_MS 1000

static uint32_t read_le32(const unsigned char *bytes)
{
    return (uint32_t)bytes[3] << 24 | (uint32_t)bytes[2] << 16 |
           (uint32_t)bytes[1] << 8 | bytes[0];
}

static int open_sensor(libusb_context *context, libusb_device_handle **handle)
{
    libusb_device **devices;
    ssize_t count = libusb_get_device_list(context, &devices);
    if (count < 0)
        return (int)count;

    libusb_device *sensor = NULL;
    for (ssize_t i = 0; i < count; i++) {
        struct libusb_device_descriptor descriptor;
        if (libusb_get_device_descriptor(devices[i], &descriptor) != 0)
            continue;
        if (descriptor.idVendor != FPC_VENDOR ||
            descriptor.idProduct != FPC_PRODUCT ||
            descriptor.bcdDevice != FPC_FIRMWARE)
            continue;
        if (sensor != NULL) {
            libusb_free_device_list(devices, 1);
            return LIBUSB_ERROR_BUSY;
        }
        sensor = devices[i];
    }

    int result = LIBUSB_ERROR_NOT_FOUND;
    if (sensor != NULL) {
        result = libusb_open(sensor, handle);
        if (result == 0) {
            printf("FPC %04x:%04x, bcdDevice=%04x, USB %03u:%03u\n",
                   FPC_VENDOR, FPC_PRODUCT, FPC_FIRMWARE,
                   libusb_get_bus_number(sensor), libusb_get_device_address(sensor));
        }
    }
    libusb_free_device_list(devices, 1);
    return result;
}

static int transfer(libusb_device_handle *handle, uint8_t type, uint8_t request,
                    uint16_t value, unsigned char *data, uint16_t size,
                    const char *name)
{
    int result = libusb_control_transfer(handle, type, request, value, 0,
                                         data, size, CONTROL_TIMEOUT_MS);
    if (result < 0)
        fprintf(stderr, "%s: %s\n", name, libusb_error_name(result));
    else
        printf("%s: %d byte\n", name, result);
    return result;
}

static int read_state(libusb_device_handle *handle)
{
    unsigned char state[72];
    int result = transfer(handle, 0xc0, 0x50, 0, state, sizeof(state), "GET_STATE");
    if (result >= 40) {
        unsigned int width = state[37] * 256u + state[36];
        unsigned int height = state[39] * 256u + state[38];
        printf("GET_STATE candidate geometry: %u x %u\n", width, height);
    }
    return result;
}

static int initialize_sensor(libusb_device_handle *handle)
{
    unsigned char session_id[4] = {0};
    int result = transfer(handle, 0x40, 0x08, 0x10, NULL, 0, "INDICATE_S_STATE");
    if (result < 0)
        return result;
    result = read_state(handle);
    if (result < 0)
        return result;
    result = transfer(handle, 0x40, 0x01, 1, session_id, sizeof(session_id), "INIT");
    if (result < 0)
        return result;
    if (result != sizeof(session_id))
        return LIBUSB_ERROR_IO;

    unsigned char data[64];
    int actual = 0;
    result = libusb_bulk_transfer(handle, FPC_BULK_IN, data, sizeof(data), &actual, 1500);
    printf("BULK IN 0x%02x: %s, %d byte\n", FPC_BULK_IN, libusb_error_name(result), actual);
    if (actual >= 12) {
        printf("Event 0x%02x, announced length %u, value 0x%x\n",
               read_le32(data), read_le32(data + 4), read_le32(data + 8));
        if (read_le32(data) == 2 && read_le32(data + 4) == (uint32_t)actual && actual >= 20) {
            unsigned int width = data[16] + 256u * data[17];
            unsigned int height = data[18] + 256u * data[19];
            printf("INIT_RESULT candidate geometry: %u x %u\n", width, height);
        }
    }
    return result;
}

int main(int argc, char **argv)
{
    if (argc != 2 || (strcmp(argv[1], "status") != 0 && strcmp(argv[1], "init") != 0)) {
        fprintf(stderr, "Usage: %s status|init\n", argv[0]);
        return 2;
    }

    libusb_context *context;
    int result = libusb_init(&context);
    if (result != 0) {
        fprintf(stderr, "libusb_init: %s\n", libusb_error_name(result));
        return 1;
    }

    libusb_device_handle *handle;
    result = open_sensor(context, &handle);
    if (result == 0) {
        result = libusb_claim_interface(handle, FPC_INTERFACE);
        if (result == 0) {
            result = strcmp(argv[1], "status") == 0 ? read_state(handle) : initialize_sensor(handle);
            libusb_release_interface(handle, FPC_INTERFACE);
        } else {
            fprintf(stderr, "USB interface claim: %s\n", libusb_error_name(result));
        }
        libusb_close(handle);
    } else {
        fprintf(stderr, "USB device open: %s\n", libusb_error_name(result));
    }
    libusb_exit(context);
    return result < 0 ? 1 : 0;
}
