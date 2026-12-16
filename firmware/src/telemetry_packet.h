#ifndef MARIPHONY_TELEMETRY_PACKET_H
#define MARIPHONY_TELEMETRY_PACKET_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MARIPHONY_TELEMETRY_PACKET_SIZE 50u
#define MARIPHONY_TELEMETRY_MAGIC 0x4D50u /* "MP" */
#define MARIPHONY_TELEMETRY_VERSION 0x01u
#define MARIPHONY_ONTOLOGY_CODE_LEN 12u

#define MARIPHONY_FLAG_PPS_LOCKED (1u << 0)
#define MARIPHONY_FLAG_EDGE_TRIGGER (1u << 1)

/**
 * Decoded 50-byte satellite / LoRa acoustic alert payload.
 */
typedef struct {
    uint64_t node_id;
    uint64_t timestamp_utc_ms;
    int32_t lat_e7;         /* WGS84 latitude * 1e7 */
    int32_t lon_e7;         /* WGS84 longitude * 1e7 */
    char ontology_code[MARIPHONY_ONTOLOGY_CODE_LEN + 1u]; /* NUL-terminated in C */
    uint8_t flags;
    uint8_t confidence_u8;  /* 0..255 mapped to [0.0, 1.0] */
    int16_t spl_db_x100;    /* Received SPL in 0.01 dB re 1 uPa */
    int16_t accel_db_x100;  /* Particle acceleration level in 0.01 dB re 1 um/s^2 */
    uint16_t battery_mv;    /* Battery voltage in mV */
    uint8_t seq_num;        /* Rolling sequence counter */
} mariphony_telemetry_t;

/**
 * Compute CRC-16-CCITT (FALSE): poly 0x1021, init 0xFFFF, no reflection/xorout.
 */
uint16_t mariphony_crc16_ccitt(const uint8_t *data, size_t len);

/**
 * Encode telemetry struct into a 50-byte big-endian wire buffer with CRC-16-CCITT.
 * Returns false on NULL pointers.
 */
bool mariphony_telemetry_encode(
    const mariphony_telemetry_t *pkt,
    uint8_t out_buf[MARIPHONY_TELEMETRY_PACKET_SIZE]
);

/**
 * Decode and validate a 50-byte wire buffer (magic, version, CRC-16-CCITT).
 * Returns false if validation fails.
 */
bool mariphony_telemetry_decode(
    const uint8_t in_buf[MARIPHONY_TELEMETRY_PACKET_SIZE],
    mariphony_telemetry_t *out_pkt
);

#ifdef __cplusplus
}
#endif

#endif /* MARIPHONY_TELEMETRY_PACKET_H */
