#include "adc_dma_hal.h"

#include <string.h>

/* Maximum stack-allocated Q7 window for host/MCU deterministic polling (no heap). */
#define MARIPHONY_HAL_MAX_POLL_SAMPLES 512u

static int32_t sign_extend_24bit(int32_t raw) {
    uint32_t masked = ((uint32_t)raw) & 0x00FFFFFFu;
    if ((masked & 0x00800000u) != 0u) {
        masked |= 0xFF000000u;
    }
    return (int32_t)masked;
}

static int8_t quantize_24bit_to_q7(int32_t sample24) {
    /* Shift 24-bit signed [-8388608, 8388607] down to [-127, 127]. */
    int32_t scaled = sample24 >> 16;
    if (scaled > 127) {
        return 127;
    }
    if (scaled < -127) {
        return -127;
    }
    return (int8_t)scaled;
}

bool mariphony_hal_init(
    mariphony_hal_ctx_t *ctx,
    const mariphony_hal_config_t *config,
    mariphony_rb_t *ring_buffer
) {
    if (ctx == NULL || config == NULL || ring_buffer == NULL) {
        return false;
    }
    if (config->sample_rate_hz == 0u || config->pps_timer_hz == 0u) {
        return false;
    }
    memset(ctx, 0, sizeof(*ctx));
    ctx->config = *config;
    ctx->ring_buffer = ring_buffer;
    return true;
}

bool mariphony_hal_start_dma(mariphony_hal_ctx_t *ctx) {
    if (ctx == NULL || ctx->ring_buffer == NULL) {
        return false;
    }
#if defined(STM32U575xx)
    /* Production STM32U5 hook: HAL_SPI_Receive_DMA(&hspi1, ...); */
#elif defined(ESP_PLATFORM)
    /* Production ESP32-S3 hook: spi_device_queue_trans(adc_spi, ...); */
#endif
    ctx->dma_running = true;
    return true;
}

bool mariphony_hal_stop_dma(mariphony_hal_ctx_t *ctx) {
    if (ctx == NULL) {
        return false;
    }
    ctx->dma_running = false;
    return true;
}

void mariphony_hal_isr_pps_edge(mariphony_hal_ctx_t *ctx, uint64_t synced_utc_ms) {
    if (ctx == NULL) {
        return;
    }
    ctx->current_utc_ms = synced_utc_ms;
    ctx->pps_tick_counter = 0u;
    ctx->pps_locked = 1u;
}

bool mariphony_hal_isr_adc_dma_frame(
    mariphony_hal_ctx_t *ctx,
    const int32_t raw_ch24[MARIPHONY_NUM_CHANNELS],
    uint32_t elapsed_ticks
) {
    if (ctx == NULL || raw_ch24 == NULL || ctx->ring_buffer == NULL || !ctx->dma_running) {
        return false;
    }

    ctx->pps_tick_counter += elapsed_ticks;
    uint32_t ticks_per_ms = ctx->config.pps_timer_hz / 1000u;
    if (ticks_per_ms > 0u) {
        while (ctx->pps_tick_counter >= ticks_per_ms) {
            ctx->pps_tick_counter -= ticks_per_ms;
            ctx->current_utc_ms += 1u;
        }
    }

    mariphony_sample_frame_t frame;
    memset(&frame, 0, sizeof(frame));
    frame.timestamp_utc_ms = ctx->current_utc_ms;
    frame.pps_subms_ticks = ctx->pps_tick_counter;
    frame.pps_locked = ctx->pps_locked;
    for (size_t ch = 0u; ch < MARIPHONY_NUM_CHANNELS; ++ch) {
        frame.channels[ch] = sign_extend_24bit(raw_ch24[ch]);
    }

    ctx->isr_frame_count += 1u;
    return mariphony_rb_push(ctx->ring_buffer, &frame);
}

bool mariphony_hal_poll_edge_trigger(
    mariphony_hal_ctx_t *ctx,
    size_t num_samples,
    mariphony_edge_result_t *out_result
) {
    if (ctx == NULL || ctx->ring_buffer == NULL || out_result == NULL) {
        return false;
    }
    if (num_samples == 0u || num_samples > MARIPHONY_HAL_MAX_POLL_SAMPLES) {
        return false;
    }
    if (mariphony_rb_available(ctx->ring_buffer) < num_samples) {
        return false;
    }

    int8_t pcm_q7[MARIPHONY_HAL_MAX_POLL_SAMPLES];
    for (size_t i = 0u; i < num_samples; ++i) {
        mariphony_sample_frame_t frame;
        if (!mariphony_rb_pop(ctx->ring_buffer, &frame)) {
            return false;
        }
        pcm_q7[i] = quantize_24bit_to_q7(frame.channels[0]);
    }

    return mariphony_edge_run_spectral_baseline(
        pcm_q7,
        num_samples,
        ctx->config.sample_rate_hz,
        ctx->config.edge_trigger_threshold,
        out_result
    );
}
