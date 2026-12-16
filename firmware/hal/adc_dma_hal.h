#ifndef MARIPHONY_ADC_DMA_HAL_H
#define MARIPHONY_ADC_DMA_HAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "edge_runner.h"
#include "ring_buffer.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Target microcontroller family selector for the Mariphony ADC/DMA HAL.
 */
typedef enum {
    MARIPHONY_MCU_HOST_SIM = 0,
    MARIPHONY_MCU_STM32U5 = 1,
    MARIPHONY_MCU_ESP32S3 = 2
} mariphony_mcu_target_t;

/**
 * Hardware configuration for 24-bit 4-channel ADS131M04 SPI/I2S DMA acquisition
 * and 1PPS GPIO capture.
 */
typedef struct {
    mariphony_mcu_target_t target;
    uint32_t sample_rate_hz;
    uint32_t pps_timer_hz;
    int32_t edge_trigger_threshold;
} mariphony_hal_config_t;

/**
 * Runtime HAL context bridging DMA interrupts into ring_buffer and edge_runner.
 */
typedef struct {
    mariphony_hal_config_t config;
    mariphony_rb_t *ring_buffer;
    uint64_t current_utc_ms;
    uint32_t pps_tick_counter;
    uint8_t pps_locked;
    bool dma_running;
    uint32_t isr_frame_count;
} mariphony_hal_ctx_t;

/**
 * Initialize the ADC DMA + PPS HAL context bound to a caller-owned ring buffer.
 */
bool mariphony_hal_init(
    mariphony_hal_ctx_t *ctx,
    const mariphony_hal_config_t *config,
    mariphony_rb_t *ring_buffer
);

/**
 * Enable SPI/I2S DMA streaming from the 4-channel 24-bit ADC.
 */
bool mariphony_hal_start_dma(mariphony_hal_ctx_t *ctx);

/**
 * Halt SPI/I2S DMA streaming cleanly.
 */
bool mariphony_hal_stop_dma(mariphony_hal_ctx_t *ctx);

/**
 * PPS GPIO rising-edge ISR hook: synchronizes UTC millisecond counter and resets
 * sub-millisecond hardware timer ticks.
 */
void mariphony_hal_isr_pps_edge(mariphony_hal_ctx_t *ctx, uint64_t synced_utc_ms);

/**
 * ADC DRDY / DMA half-complete ISR hook: converts 4x 24-bit signed raw words
 * (P, Vx, Vy, Vz) into a timestamped mariphony_sample_frame_t and pushes into
 * the lock-free ring buffer.
 */
bool mariphony_hal_isr_adc_dma_frame(
    mariphony_hal_ctx_t *ctx,
    const int32_t raw_ch24[MARIPHONY_NUM_CHANNELS],
    uint32_t elapsed_ticks
);

/**
 * Drain up to num_samples frames from the ring buffer, quantize channel 0 (P)
 * from 24-bit signed PCM to Q7 INT8, and invoke mariphony_edge_run_spectral_baseline.
 */
bool mariphony_hal_poll_edge_trigger(
    mariphony_hal_ctx_t *ctx,
    size_t num_samples,
    mariphony_edge_result_t *out_result
);

#ifdef __cplusplus
}
#endif

#endif /* MARIPHONY_ADC_DMA_HAL_H */
