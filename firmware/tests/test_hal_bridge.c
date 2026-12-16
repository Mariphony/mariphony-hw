#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "adc_dma_hal.h"

#define TEST_RB_CAP 512u
#define TEST_WINDOW 256u

int main(void) {
    mariphony_sample_frame_t storage[TEST_RB_CAP];
    mariphony_rb_t rb;
    assert(mariphony_rb_init(&rb, storage, TEST_RB_CAP));

    mariphony_hal_config_t cfg = {
        .target = MARIPHONY_MCU_STM32U5,
        .sample_rate_hz = 4000u,
        .pps_timer_hz = 1000000u,
        .edge_trigger_threshold = 50
    };
    mariphony_hal_ctx_t hal;
    assert(mariphony_hal_init(&hal, &cfg, &rb));
    assert(mariphony_hal_start_dma(&hal));

    /* Simulate 1PPS lock at UTC 1700000000000 ms */
    mariphony_hal_isr_pps_edge(&hal, 1700000000000ULL);
    assert(hal.pps_locked == 1u);

    /* Push 256 synchronized 4-channel frames with a strong 50 Hz whale-band tone */
    for (size_t i = 0u; i < TEST_WINDOW; ++i) {
        double phase = 2.0 * 3.141592653589793 * 50.0 * ((double)i / 4000.0);
        int32_t p24 = (int32_t)(sin(phase) * 6500000.0);
        int32_t raw[MARIPHONY_NUM_CHANNELS] = { p24, 1200, -1200, 400 };
        assert(mariphony_hal_isr_adc_dma_frame(&hal, raw, 250u));
    }

    assert(hal.isr_frame_count == TEST_WINDOW);
    assert(mariphony_rb_available(&rb) == TEST_WINDOW);
    /* 256 frames * 0.25 ms = 64 ms elapsed */
    assert(hal.current_utc_ms == 1700000000064ULL);

    mariphony_edge_result_t res;
    assert(mariphony_hal_poll_edge_trigger(&hal, TEST_WINDOW, &res));
    assert(res.triggered);
    assert(mariphony_hal_stop_dma(&hal));

    printf("HAL DMA -> ring_buffer -> edge_runner bridge tests passed.\n");
    return 0;
}
