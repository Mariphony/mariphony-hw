#ifndef MARIPHONY_EDGE_RUNNER_H
#define MARIPHONY_EDGE_RUNNER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MARIPHONY_EDGE_MODEL_MAGIC 0x4D414931u /* "MAI1" */
#define MARIPHONY_EDGE_MAX_CLASSES 8u

typedef enum {
    MARIPHONY_CLASS_AMBIENT = 0,
    MARIPHONY_CLASS_WHALE_BIO = 1,
    MARIPHONY_CLASS_VESSEL_ANT = 2
} mariphony_edge_class_t;

/**
 * Quantized INT8 model descriptor exported by mariphony-ai (ONNX/TFLite-Micro).
 */
typedef struct {
    uint32_t magic;
    uint16_t version;
    uint16_t num_features;
    uint16_t num_classes;
    const int8_t *weights; /* Row-major [num_classes x num_features] */
    const int32_t *bias;   /* [num_classes] */
    int32_t output_shift;  /* Right-shift for fixed-point logit scaling */
    const char *const *class_ontology_codes;
} mariphony_int8_model_t;

/**
 * Result of an Edge-AI inference or spectral baseline trigger pass.
 */
typedef struct {
    bool triggered;
    uint8_t class_index;
    uint8_t confidence_u8;
    int32_t whale_band_energy;
    int32_t vessel_band_energy;
    char ontology_code[13];
} mariphony_edge_result_t;

/**
 * Validate an INT8 model descriptor before execution.
 */
bool mariphony_edge_validate_model(const mariphony_int8_model_t *model);

/**
 * Execute an INT8 quantized linear classifier over INT8 input features.
 * Pure integer arithmetic (no heap allocation, no FPU required).
 */
bool mariphony_edge_run_int8(
    const mariphony_int8_model_t *model,
    const int8_t *input_features,
    mariphony_edge_result_t *out_result
);

/**
 * Working quantized spectral energy + whale/vessel trigger baseline.
 * Computes integer Goertzel-like band energy on quantized INT8/INT16 PCM frames
 * (scaled to INT8 [-127, 127]) for low-frequency whale band vs. mid-band vessel energy.
 */
bool mariphony_edge_run_spectral_baseline(
    const int8_t *pcm_q7,
    size_t num_samples,
    uint32_t sample_rate_hz,
    int32_t trigger_threshold,
    mariphony_edge_result_t *out_result
);

/**
 * On-device active acoustic intensity 3D bearing estimate (Nehorai & Paldi, 1994).
 * Computed from collocated 4-channel (P, Vx, Vy, Vz) frames without modifying
 * the 50-byte satellite telemetry wire format.
 */
typedef struct {
    float azimuth_deg;   /* [0, 360) deg clockwise from North (+y) toward source */
    float elevation_deg; /* [-90, 90] deg (+z Up) */
    float intensity_mag; /* Active intensity magnitude (arbitrary ADC units^2) */
} mariphony_edge_bearing_t;

bool mariphony_edge_estimate_bearing(
    const int32_t *p_samples,
    const int32_t *vx_samples,
    const int32_t *vy_samples,
    const int32_t *vz_samples,
    size_t num_samples,
    mariphony_edge_bearing_t *out_bearing
);

#ifdef __cplusplus
}
#endif

#endif /* MARIPHONY_EDGE_RUNNER_H */
