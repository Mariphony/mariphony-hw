#include "edge_runner.h"

#include <math.h>
#include <string.h>

static void copy_ontology_code(char dst[13], const char *src) {
    memset(dst, 0, 13u);
    if (src == NULL) {
        return;
    }
    for (size_t i = 0u; i < 12u && src[i] != '\0'; ++i) {
        dst[i] = src[i];
    }
}

bool mariphony_edge_validate_model(const mariphony_int8_model_t *model) {
    if (model == NULL) {
        return false;
    }
    if (model->magic != MARIPHONY_EDGE_MODEL_MAGIC || model->version == 0u) {
        return false;
    }
    if (model->num_features == 0u || model->num_classes == 0u ||
        model->num_classes > MARIPHONY_EDGE_MAX_CLASSES) {
        return false;
    }
    if (model->weights == NULL || model->bias == NULL || model->class_ontology_codes == NULL) {
        return false;
    }
    return true;
}

bool mariphony_edge_run_int8(
    const mariphony_int8_model_t *model,
    const int8_t *input_features,
    mariphony_edge_result_t *out_result
) {
    if (!mariphony_edge_validate_model(model) || input_features == NULL || out_result == NULL) {
        return false;
    }

    int32_t logits[MARIPHONY_EDGE_MAX_CLASSES];
    int32_t best_logit = INT32_MIN;
    int32_t second_logit = INT32_MIN;
    uint8_t best_idx = 0u;

    for (uint16_t c = 0u; c < model->num_classes; ++c) {
        int32_t acc = model->bias[c];
        const int8_t *w_row = &model->weights[(size_t)c * (size_t)model->num_features];
        for (uint16_t f = 0u; f < model->num_features; ++f) {
            acc += (int32_t)w_row[f] * (int32_t)input_features[f];
        }
        if (model->output_shift > 0) {
            acc >>= model->output_shift;
        }
        logits[c] = acc;

        if (acc > best_logit) {
            second_logit = best_logit;
            best_logit = acc;
            best_idx = (uint8_t)c;
        } else if (acc > second_logit) {
            second_logit = acc;
        }
    }

    memset(out_result, 0, sizeof(*out_result));
    out_result->class_index = best_idx;
    out_result->triggered = (best_idx != MARIPHONY_CLASS_AMBIENT) && (best_logit > 0);

    int64_t margin = (model->num_classes > 1u)
        ? ((int64_t)best_logit - (int64_t)second_logit)
        : (int64_t)best_logit;
    if (margin < 0) {
        margin = 0;
    }
    int64_t conf = 128 + (margin * 4);
    if (conf > 255) {
        conf = 255;
    }
    out_result->confidence_u8 = (uint8_t)conf;
    copy_ontology_code(out_result->ontology_code, model->class_ontology_codes[best_idx]);
    (void)logits;
    return true;
}

/* Integer Goertzel-style quadrature energy at target_hz using 32-entry Q7 LUT */
static int32_t band_energy_q7(
    const int8_t *pcm_q7,
    size_t num_samples,
    uint32_t sample_rate_hz,
    uint32_t target_hz
) {
    /*
     * Pure integer fixed-point correlation using 32-entry full-wave Q7 LUT ([-127, 127])
     * to remain strictly no_std and FPU-free on Cortex-M0/M4/ESP32.
     */
    static const int16_t sin_lut_32[32] = {
        0,   25,  49,  71,  90,  106, 118, 125,
        127, 125, 118, 106, 90,  71,  49,  25,
        0,   -25, -49, -71, -90, -106,-118,-125,
        -127,-125,-118,-106,-90, -71, -49, -25
    };

    if (sample_rate_hz == 0u || target_hz == 0u || num_samples == 0u) {
        return 0;
    }

    int64_t acc_i = 0;
    int64_t acc_q = 0;
    uint64_t phase_step = ((uint64_t)target_hz << 32) / (uint64_t)sample_rate_hz;
    uint64_t phase = 0u;

    for (size_t n = 0u; n < num_samples; ++n) {
        uint32_t idx = (uint32_t)((phase >> 27) & 31u);
        uint32_t cos_idx = (idx + 8u) & 31u;
        int32_t x = (int32_t)pcm_q7[n];
        acc_i += (int64_t)x * (int64_t)sin_lut_32[cos_idx];
        acc_q += (int64_t)x * (int64_t)sin_lut_32[idx];
        phase += phase_step;
    }

    int64_t norm_i = acc_i / (int64_t)num_samples;
    int64_t norm_q = acc_q / (int64_t)num_samples;
    int64_t power = (norm_i * norm_i + norm_q * norm_q) >> 10;
    if (power > INT32_MAX) {
        return INT32_MAX;
    }
    return (int32_t)power;
}

bool mariphony_edge_run_spectral_baseline(
    const int8_t *pcm_q7,
    size_t num_samples,
    uint32_t sample_rate_hz,
    int32_t trigger_threshold,
    mariphony_edge_result_t *out_result
) {
    if (pcm_q7 == NULL || num_samples < 16u || sample_rate_hz == 0u || out_result == NULL) {
        return false;
    }

    /* Whale band (~50 Hz mysticete) vs. Vessel band (~250 Hz cavitation/propeller) */
    int32_t e_whale = band_energy_q7(pcm_q7, num_samples, sample_rate_hz, 50u);
    int32_t e_vessel = band_energy_q7(pcm_q7, num_samples, sample_rate_hz, 250u);

    memset(out_result, 0, sizeof(*out_result));
    out_result->whale_band_energy = e_whale;
    out_result->vessel_band_energy = e_vessel;

    if (e_whale < trigger_threshold && e_vessel < trigger_threshold) {
        out_result->triggered = false;
        out_result->class_index = MARIPHONY_CLASS_AMBIENT;
        out_result->confidence_u8 = 180u;
        copy_ontology_code(out_result->ontology_code, "GEO.OCEAN");
        return true;
    }

    out_result->triggered = true;
    if (e_whale >= e_vessel) {
        out_result->class_index = MARIPHONY_CLASS_WHALE_BIO;
        copy_ontology_code(out_result->ontology_code, "BIO.MAMMAL");
        int32_t ratio = (e_vessel > 0) ? ((e_whale * 64) / (e_whale + e_vessel)) : 64;
        int32_t conf = 160 + ratio;
        out_result->confidence_u8 = (uint8_t)(conf > 255 ? 255 : conf);
    } else {
        out_result->class_index = MARIPHONY_CLASS_VESSEL_ANT;
        copy_ontology_code(out_result->ontology_code, "ANT.SHIPPING");
        int32_t ratio = (e_whale > 0) ? ((e_vessel * 64) / (e_whale + e_vessel)) : 64;
        int32_t conf = 160 + ratio;
        out_result->confidence_u8 = (uint8_t)(conf > 255 ? 255 : conf);
    }

    return true;
}

bool mariphony_edge_estimate_bearing(
    const int32_t *p_samples,
    const int32_t *vx_samples,
    const int32_t *vy_samples,
    const int32_t *vz_samples,
    size_t num_samples,
    mariphony_edge_bearing_t *out_bearing
) {
    if (p_samples == NULL || vx_samples == NULL || vy_samples == NULL ||
        vz_samples == NULL || num_samples < 8u || out_bearing == NULL) {
        return false;
    }

    double mean_p = 0.0;
    double mean_vx = 0.0;
    double mean_vy = 0.0;
    double mean_vz = 0.0;
    for (size_t i = 0u; i < num_samples; ++i) {
        mean_p += (double)p_samples[i];
        mean_vx += (double)vx_samples[i];
        mean_vy += (double)vy_samples[i];
        mean_vz += (double)vz_samples[i];
    }
    const double inv_n = 1.0 / (double)num_samples;
    mean_p *= inv_n;
    mean_vx *= inv_n;
    mean_vy *= inv_n;
    mean_vz *= inv_n;

    double ix = 0.0;
    double iy = 0.0;
    double iz = 0.0;
    for (size_t i = 0u; i < num_samples; ++i) {
        const double dp = (double)p_samples[i] - mean_p;
        ix += dp * ((double)vx_samples[i] - mean_vx);
        iy += dp * ((double)vy_samples[i] - mean_vy);
        iz += dp * ((double)vz_samples[i] - mean_vz);
    }
    ix *= inv_n;
    iy *= inv_n;
    iz *= inv_n;

    const double mag = sqrt(ix * ix + iy * iy + iz * iz);
    if (mag <= 1e-12) {
        return false;
    }

    /* Bearing toward source is -I / ||I|| for outgoing-wave velocity sign */
    const double ux = -ix / mag;
    const double uy = -iy / mag;
    double uz = -iz / mag;
    if (uz > 1.0) uz = 1.0;
    if (uz < -1.0) uz = -1.0;

    const double rad_to_deg = 57.2957795130823208768;
    double az = atan2(ux, uy) * rad_to_deg;
    if (az < 0.0) {
        az += 360.0;
    }
    if (az >= 360.0) {
        az = 0.0;
    }
    const double el = asin(uz) * rad_to_deg;

    out_bearing->azimuth_deg = (float)az;
    out_bearing->elevation_deg = (float)el;
    out_bearing->intensity_mag = (float)mag;
    return true;
}
