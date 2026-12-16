#include "telemetry_packet.h"

#include <string.h>

static void write_u16_be(uint8_t *dst, uint16_t val) {
    dst[0] = (uint8_t)((val >> 8) & 0xFFu);
    dst[1] = (uint8_t)(val & 0xFFu);
}

static void write_u32_be(uint8_t *dst, uint32_t val) {
    dst[0] = (uint8_t)((val >> 24) & 0xFFu);
    dst[1] = (uint8_t)((val >> 16) & 0xFFu);
    dst[2] = (uint8_t)((val >> 8) & 0xFFu);
    dst[3] = (uint8_t)(val & 0xFFu);
}

static void write_u64_be(uint8_t *dst, uint64_t val) {
    dst[0] = (uint8_t)((val >> 56) & 0xFFu);
    dst[1] = (uint8_t)((val >> 48) & 0xFFu);
    dst[2] = (uint8_t)((val >> 40) & 0xFFu);
    dst[3] = (uint8_t)((val >> 32) & 0xFFu);
    dst[4] = (uint8_t)((val >> 24) & 0xFFu);
    dst[5] = (uint8_t)((val >> 16) & 0xFFu);
    dst[6] = (uint8_t)((val >> 8) & 0xFFu);
    dst[7] = (uint8_t)(val & 0xFFu);
}

static uint16_t read_u16_be(const uint8_t *src) {
    return (uint16_t)(((uint16_t)src[0] << 8) | (uint16_t)src[1]);
}

static uint32_t read_u32_be(const uint8_t *src) {
    return ((uint32_t)src[0] << 24) | ((uint32_t)src[1] << 16) | ((uint32_t)src[2] << 8) |
           (uint32_t)src[3];
}

static uint64_t read_u64_be(const uint8_t *src) {
    return ((uint64_t)src[0] << 56) | ((uint64_t)src[1] << 48) | ((uint64_t)src[2] << 40) |
           ((uint64_t)src[3] << 32) | ((uint64_t)src[4] << 24) | ((uint64_t)src[5] << 16) |
           ((uint64_t)src[6] << 8) | (uint64_t)src[7];
}

uint16_t mariphony_crc16_ccitt(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFFu;
    if (data == NULL) {
        return crc;
    }
    for (size_t i = 0u; i < len; ++i) {
        crc ^= (uint16_t)data[i] << 8;
        for (uint8_t bit = 0u; bit < 8u; ++bit) {
            if ((crc & 0x8000u) != 0u) {
                crc = (uint16_t)((crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

bool mariphony_telemetry_encode(
    const mariphony_telemetry_t *pkt,
    uint8_t out_buf[MARIPHONY_TELEMETRY_PACKET_SIZE]
) {
    if (pkt == NULL || out_buf == NULL) {
        return false;
    }

    memset(out_buf, 0, MARIPHONY_TELEMETRY_PACKET_SIZE);

    write_u16_be(&out_buf[0], MARIPHONY_TELEMETRY_MAGIC);
    out_buf[2] = MARIPHONY_TELEMETRY_VERSION;
    out_buf[3] = pkt->flags;
    write_u64_be(&out_buf[4], pkt->node_id);
    write_u64_be(&out_buf[12], pkt->timestamp_utc_ms);
    write_u32_be(&out_buf[20], (uint32_t)pkt->lat_e7);
    write_u32_be(&out_buf[24], (uint32_t)pkt->lon_e7);

    /* Copy up to 12 bytes of ontology code, zero-padded */
    for (size_t i = 0u; i < MARIPHONY_ONTOLOGY_CODE_LEN; ++i) {
        if (pkt->ontology_code[i] == '\0') {
            break;
        }
        out_buf[28u + i] = (uint8_t)pkt->ontology_code[i];
    }

    out_buf[40] = pkt->confidence_u8;
    write_u16_be(&out_buf[41], (uint16_t)pkt->spl_db_x100);
    write_u16_be(&out_buf[43], (uint16_t)pkt->accel_db_x100);
    write_u16_be(&out_buf[45], pkt->battery_mv);
    out_buf[47] = pkt->seq_num;

    uint16_t crc = mariphony_crc16_ccitt(out_buf, 48u);
    write_u16_be(&out_buf[48], crc);
    return true;
}

bool mariphony_telemetry_decode(
    const uint8_t in_buf[MARIPHONY_TELEMETRY_PACKET_SIZE],
    mariphony_telemetry_t *out_pkt
) {
    if (in_buf == NULL || out_pkt == NULL) {
        return false;
    }

    uint16_t magic = read_u16_be(&in_buf[0]);
    if (magic != MARIPHONY_TELEMETRY_MAGIC) {
        return false;
    }
    if (in_buf[2] != MARIPHONY_TELEMETRY_VERSION) {
        return false;
    }

    uint16_t expected_crc = mariphony_crc16_ccitt(in_buf, 48u);
    uint16_t actual_crc = read_u16_be(&in_buf[48]);
    if (expected_crc != actual_crc) {
        return false;
    }

    memset(out_pkt, 0, sizeof(*out_pkt));
    out_pkt->flags = in_buf[3];
    out_pkt->node_id = read_u64_be(&in_buf[4]);
    out_pkt->timestamp_utc_ms = read_u64_be(&in_buf[12]);
    out_pkt->lat_e7 = (int32_t)read_u32_be(&in_buf[20]);
    out_pkt->lon_e7 = (int32_t)read_u32_be(&in_buf[24]);

    memcpy(out_pkt->ontology_code, &in_buf[28], MARIPHONY_ONTOLOGY_CODE_LEN);
    out_pkt->ontology_code[MARIPHONY_ONTOLOGY_CODE_LEN] = '\0';

    out_pkt->confidence_u8 = in_buf[40];
    out_pkt->spl_db_x100 = (int16_t)read_u16_be(&in_buf[41]);
    out_pkt->accel_db_x100 = (int16_t)read_u16_be(&in_buf[43]);
    out_pkt->battery_mv = read_u16_be(&in_buf[45]);
    out_pkt->seq_num = in_buf[47];

    return true;
}
