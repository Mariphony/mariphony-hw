#include "ring_buffer.h"

static bool is_power_of_two(size_t n) {
    return (n >= 2u) && ((n & (n - 1u)) == 0u);
}

bool mariphony_rb_init(mariphony_rb_t *rb, mariphony_sample_frame_t *storage, size_t capacity) {
    if (rb == NULL || storage == NULL || !is_power_of_two(capacity)) {
        return false;
    }
    rb->buffer = storage;
    rb->capacity = capacity;
    rb->mask = capacity - 1u;
    atomic_init(&rb->head, 0u);
    atomic_init(&rb->tail, 0u);
    atomic_init(&rb->dropped_frames, 0u);
    return true;
}

bool mariphony_rb_push(mariphony_rb_t *rb, const mariphony_sample_frame_t *frame) {
    if (rb == NULL || frame == NULL) {
        return false;
    }
    size_t head = atomic_load_explicit(&rb->head, memory_order_relaxed);
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_acquire);

    if ((head - tail) >= rb->capacity) {
        atomic_fetch_add_explicit(&rb->dropped_frames, 1u, memory_order_relaxed);
        return false;
    }

    rb->buffer[head & rb->mask] = *frame;
    atomic_store_explicit(&rb->head, head + 1u, memory_order_release);
    return true;
}

bool mariphony_rb_pop(mariphony_rb_t *rb, mariphony_sample_frame_t *out_frame) {
    if (rb == NULL || out_frame == NULL) {
        return false;
    }
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_relaxed);
    size_t head = atomic_load_explicit(&rb->head, memory_order_acquire);

    if (head == tail) {
        return false;
    }

    *out_frame = rb->buffer[tail & rb->mask];
    atomic_store_explicit(&rb->tail, tail + 1u, memory_order_release);
    return true;
}

size_t mariphony_rb_available(const mariphony_rb_t *rb) {
    if (rb == NULL) {
        return 0u;
    }
    size_t head = atomic_load_explicit(&rb->head, memory_order_acquire);
    size_t tail = atomic_load_explicit(&rb->tail, memory_order_acquire);
    return head - tail;
}

size_t mariphony_rb_free_space(const mariphony_rb_t *rb) {
    if (rb == NULL) {
        return 0u;
    }
    size_t avail = mariphony_rb_available(rb);
    return (avail >= rb->capacity) ? 0u : (rb->capacity - avail);
}
