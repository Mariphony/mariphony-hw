#ifndef MARIPHONY_RING_BUFFER_H
#define MARIPHONY_RING_BUFFER_H

#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MARIPHONY_NUM_CHANNELS 4u

/**
 * Synchronized 4-channel acoustic & vector-sensor frame:
 *   channels[0] = P  (Hydrophone pressure, 24-bit sign-extended)
 *   channels[1] = Vx (Vector sensor X-axis)
 *   channels[2] = Vy (Vector sensor Y-axis)
 *   channels[3] = Vz (Vector sensor Z-axis)
 */
typedef struct {
    uint64_t timestamp_utc_ms;
    uint32_t pps_subms_ticks;
    uint8_t pps_locked;
    uint8_t reserved[3];
    int32_t channels[MARIPHONY_NUM_CHANNELS];
} mariphony_sample_frame_t;

/**
 * Lock-free Single-Producer / Single-Consumer (SPSC) DMA ring buffer.
 * Capacity must be a power of two >= 2.
 */
typedef struct {
    mariphony_sample_frame_t *buffer;
    size_t capacity;
    size_t mask;
    atomic_size_t head;
    atomic_size_t tail;
    atomic_size_t dropped_frames;
} mariphony_rb_t;

/**
 * Initialize ring buffer over caller-provided static storage.
 * Returns false if buffer is NULL or capacity is not a power of two >= 2.
 */
bool mariphony_rb_init(mariphony_rb_t *rb, mariphony_sample_frame_t *storage, size_t capacity);

/**
 * Push one synchronized 4-channel frame (producer / DMA ISR context).
 * Returns false and increments dropped_frames if the ring buffer is full.
 */
bool mariphony_rb_push(mariphony_rb_t *rb, const mariphony_sample_frame_t *frame);

/**
 * Pop one synchronized 4-channel frame (consumer / Edge-AI task context).
 * Returns false if the ring buffer is empty.
 */
bool mariphony_rb_pop(mariphony_rb_t *rb, mariphony_sample_frame_t *out_frame);

/**
 * Return the number of frames currently available to read.
 */
size_t mariphony_rb_available(const mariphony_rb_t *rb);

/**
 * Return the number of free frame slots remaining.
 */
size_t mariphony_rb_free_space(const mariphony_rb_t *rb);

#ifdef __cplusplus
}
#endif

#endif /* MARIPHONY_RING_BUFFER_H */
