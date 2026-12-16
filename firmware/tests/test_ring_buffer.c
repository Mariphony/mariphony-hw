#include "ring_buffer.h"

#include <assert.h>
#include <stdio.h>

int main(void) {
    mariphony_sample_frame_t storage[4];
    mariphony_rb_t rb;

    /* Invalid capacity (not power of two) must fail */
    mariphony_sample_frame_t bad_storage[3];
    assert(!mariphony_rb_init(&rb, bad_storage, 3u));
    assert(!mariphony_rb_init(&rb, NULL, 4u));
    assert(!mariphony_rb_init(NULL, storage, 4u));

    assert(mariphony_rb_init(&rb, storage, 4u));
    assert(mariphony_rb_available(&rb) == 0u);
    assert(mariphony_rb_free_space(&rb) == 4u);

    /* Fill all 4 slots */
    for (int32_t i = 0; i < 4; ++i) {
        mariphony_sample_frame_t f = {
            .timestamp_utc_ms = 1700000000000ULL + (uint64_t)i,
            .pps_subms_ticks = (uint32_t)(i * 100),
            .pps_locked = 1u,
            .channels = {i * 10, i * 10 + 1, i * 10 + 2, i * 10 + 3}
        };
        assert(mariphony_rb_push(&rb, &f));
    }
    assert(mariphony_rb_available(&rb) == 4u);
    assert(mariphony_rb_free_space(&rb) == 0u);

    /* Overflow push must fail and increment dropped_frames */
    mariphony_sample_frame_t overflow = {.timestamp_utc_ms = 999ULL};
    assert(!mariphony_rb_push(&rb, &overflow));
    assert(atomic_load(&rb.dropped_frames) == 1u);

    /* Pop 2 frames and verify wraparound on subsequent pushes */
    mariphony_sample_frame_t out;
    for (int32_t i = 0; i < 2; ++i) {
        assert(mariphony_rb_pop(&rb, &out));
        assert(out.timestamp_utc_ms == 1700000000000ULL + (uint64_t)i);
        assert(out.pps_locked == 1u);
        assert(out.channels[0] == i * 10);
        assert(out.channels[3] == i * 10 + 3);
    }
    assert(mariphony_rb_available(&rb) == 2u);
    assert(mariphony_rb_free_space(&rb) == 2u);

    /* Push 2 more frames across wraparound boundary */
    for (int32_t i = 4; i < 6; ++i) {
        mariphony_sample_frame_t f = {
            .timestamp_utc_ms = 1700000000000ULL + (uint64_t)i,
            .pps_subms_ticks = (uint32_t)(i * 100),
            .pps_locked = 1u,
            .channels = {-i * 100, i * 100, -i * 50, i * 50}
        };
        assert(mariphony_rb_push(&rb, &f));
    }

    /* Drain all 4 remaining frames in FIFO order */
    for (int32_t i = 2; i < 6; ++i) {
        assert(mariphony_rb_pop(&rb, &out));
        assert(out.timestamp_utc_ms == 1700000000000ULL + (uint64_t)i);
        if (i >= 4) {
            assert(out.channels[0] == -i * 100);
            assert(out.channels[1] == i * 100);
        }
    }

    assert(!mariphony_rb_pop(&rb, &out));
    assert(mariphony_rb_available(&rb) == 0u);
    printf("test_ring_buffer: ALL PASSED\n");
    return 0;
}
