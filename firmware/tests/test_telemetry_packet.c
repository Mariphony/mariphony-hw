#include "telemetry_packet.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    mariphony_telemetry_t pkt = {
        .node_id = 0x0102030405060708ULL,
        .timestamp_utc_ms = 1734350400123ULL,
        .lat_e7 = 367521000,   /* 36.7521000 deg N (Monterey Canyon) */
        .lon_e7 = -1220295000, /* -122.0295000 deg W */
        .ontology_code = "BIO.MAMMAL",
        .flags = MARIPHONY_FLAG_PPS_LOCKED | MARIPHONY_FLAG_EDGE_TRIGGER,
        .confidence_u8 = 230u,
        .spl_db_x100 = 14250,   /* 142.50 dB re 1 uPa */
        .accel_db_x100 = -1250, /* -12.50 dB */
        .battery_mv = 7180u,
        .seq_num = 42u
    };

    uint8_t wire[MARIPHONY_TELEMETRY_PACKET_SIZE];
    assert(mariphony_telemetry_encode(&pkt, wire));
    assert(wire[0] == 0x4Du && wire[1] == 0x50u);
    assert(wire[2] == MARIPHONY_TELEMETRY_VERSION);

    mariphony_telemetry_t decoded;
    assert(mariphony_telemetry_decode(wire, &decoded));
    assert(decoded.node_id == pkt.node_id);
    assert(decoded.timestamp_utc_ms == pkt.timestamp_utc_ms);
    assert(decoded.lat_e7 == pkt.lat_e7);
    assert(decoded.lon_e7 == pkt.lon_e7);
    assert(strcmp(decoded.ontology_code, "BIO.MAMMAL") == 0);
    assert(decoded.flags == pkt.flags);
    assert(decoded.confidence_u8 == pkt.confidence_u8);
    assert(decoded.spl_db_x100 == pkt.spl_db_x100);
    assert(decoded.accel_db_x100 == pkt.accel_db_x100);
    assert(decoded.battery_mv == pkt.battery_mv);
    assert(decoded.seq_num == pkt.seq_num);

    /* Single-bit corruption anywhere in the 50-byte frame must fail CRC/header check */
    for (size_t byte_idx = 0u; byte_idx < MARIPHONY_TELEMETRY_PACKET_SIZE; ++byte_idx) {
        uint8_t corrupted[MARIPHONY_TELEMETRY_PACKET_SIZE];
        memcpy(corrupted, wire, MARIPHONY_TELEMETRY_PACKET_SIZE);
        corrupted[byte_idx] ^= 0x01u;
        assert(!mariphony_telemetry_decode(corrupted, &decoded));
    }

    printf("test_telemetry_packet: ALL PASSED\n");
    return 0;
}
