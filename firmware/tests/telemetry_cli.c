#include "telemetry_packet.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int hex_to_bytes(const char *hex, uint8_t *out, size_t max_bytes) {
    size_t len = strlen(hex);
    if (len != max_bytes * 2u) {
        return -1;
    }
    for (size_t i = 0u; i < max_bytes; ++i) {
        unsigned int byte_val = 0u;
        if (sscanf(&hex[i * 2u], "%2x", &byte_val) != 1) {
            return -1;
        }
        out[i] = (uint8_t)byte_val;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: telemetry_cli <encode_sample | decode <100-char-hex>>\n");
        return 2;
    }

    if (strcmp(argv[1], "encode_sample") == 0) {
        mariphony_telemetry_t pkt = {
            .node_id = 0x0102030405060708ULL,
            .timestamp_utc_ms = 1734350400123ULL,
            .lat_e7 = 367521000,
            .lon_e7 = -1220295000,
            .ontology_code = "BIO.MAMMAL",
            .flags = MARIPHONY_FLAG_PPS_LOCKED | MARIPHONY_FLAG_EDGE_TRIGGER,
            .confidence_u8 = 230u,
            .spl_db_x100 = 14250,
            .accel_db_x100 = -1250,
            .battery_mv = 7180u,
            .seq_num = 42u
        };
        uint8_t wire[MARIPHONY_TELEMETRY_PACKET_SIZE];
        if (!mariphony_telemetry_encode(&pkt, wire)) {
            return 1;
        }
        for (size_t i = 0u; i < MARIPHONY_TELEMETRY_PACKET_SIZE; ++i) {
            printf("%02x", wire[i]);
        }
        printf("\n");
        return 0;
    }

    if (strcmp(argv[1], "decode") == 0 && argc == 3) {
        uint8_t wire[MARIPHONY_TELEMETRY_PACKET_SIZE];
        if (hex_to_bytes(argv[2], wire, MARIPHONY_TELEMETRY_PACKET_SIZE) != 0) {
            return 1;
        }
        mariphony_telemetry_t pkt;
        if (!mariphony_telemetry_decode(wire, &pkt)) {
            return 1;
        }
        printf(
            "%llu,%llu,%d,%d,%s,%u,%u,%d,%d,%u,%u\n",
            (unsigned long long)pkt.node_id,
            (unsigned long long)pkt.timestamp_utc_ms,
            (int)pkt.lat_e7,
            (int)pkt.lon_e7,
            pkt.ontology_code,
            (unsigned int)pkt.flags,
            (unsigned int)pkt.confidence_u8,
            (int)pkt.spl_db_x100,
            (int)pkt.accel_db_x100,
            (unsigned int)pkt.battery_mv,
            (unsigned int)pkt.seq_num
        );
        return 0;
    }

    return 2;
}
