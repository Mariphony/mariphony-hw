#include "edge_runner.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static void generate_sine_q7(int8_t *out, size_t n, uint32_t fs_hz, double freq_hz, double amp) {
    const double two_pi = 6.28318530717958647692;
    for (size_t i = 0u; i < n; ++i) {
        double v = amp * sin(two_pi * freq_hz * ((double)i / (double)fs_hz));
        if (v > 127.0) v = 127.0;
        if (v < -127.0) v = -127.0;
        out[i] = (int8_t)v;
    }
}

int main(void) {
    /* 1. Test INT8 quantized linear classifier head */
    static const int8_t weights[3 * 4] = {
        /* Class 0: AMBIENT */   10,  10, -20, -20,
        /* Class 1: WHALE */     40, -10,  30, -10,
        /* Class 2: VESSEL */   -10,  45, -10,  35
    };
    static const int32_t bias[3] = {0, 10, 5};
    static const char *codes[3] = {"GEO.AMBIENT", "BIO.MAMMAL", "ANT.SHIPPING"};

    mariphony_int8_model_t model = {
        .magic = MARIPHONY_EDGE_MODEL_MAGIC,
        .version = 1u,
        .num_features = 4u,
        .num_classes = 3u,
        .weights = weights,
        .bias = bias,
        .output_shift = 2,
        .class_ontology_codes = codes
    };
    assert(mariphony_edge_validate_model(&model));

    int8_t whale_feats[4] = {60, 5, 50, 0};
    mariphony_edge_result_t res;
    assert(mariphony_edge_run_int8(&model, whale_feats, &res));
    assert(res.triggered);
    assert(res.class_index == MARIPHONY_CLASS_WHALE_BIO);
    assert(strcmp(res.ontology_code, "BIO.MAMMAL") == 0);

    int8_t vessel_feats[4] = {0, 70, 0, 60};
    assert(mariphony_edge_run_int8(&model, vessel_feats, &res));
    assert(res.triggered);
    assert(res.class_index == MARIPHONY_CLASS_VESSEL_ANT);
    assert(strcmp(res.ontology_code, "ANT.SHIPPING") == 0);

    /* 2. Test spectral energy whale/vessel trigger baseline */
    int8_t pcm[1024];
    const uint32_t fs = 4000u;

    /* Quiet ambient noise */
    memset(pcm, 0, sizeof(pcm));
    assert(mariphony_edge_run_spectral_baseline(pcm, 1024u, fs, 50, &res));
    assert(!res.triggered);
    assert(res.class_index == MARIPHONY_CLASS_AMBIENT);
    assert(strcmp(res.ontology_code, "GEO.OCEAN") == 0);

    /* 50 Hz whale call */
    generate_sine_q7(pcm, 1024u, fs, 50.0, 100.0);
    assert(mariphony_edge_run_spectral_baseline(pcm, 1024u, fs, 50, &res));
    assert(res.triggered);
    assert(res.class_index == MARIPHONY_CLASS_WHALE_BIO);
    assert(res.whale_band_energy > res.vessel_band_energy);
    assert(strcmp(res.ontology_code, "BIO.MAMMAL") == 0);

    /* 250 Hz vessel cavitation tone */
    generate_sine_q7(pcm, 1024u, fs, 250.0, 100.0);
    assert(mariphony_edge_run_spectral_baseline(pcm, 1024u, fs, 50, &res));
    assert(res.triggered);
    assert(res.class_index == MARIPHONY_CLASS_VESSEL_ANT);
    assert(res.vessel_band_energy > res.whale_band_energy);
    assert(strcmp(res.ontology_code, "ANT.SHIPPING") == 0);

    /* 3. Test 4-quadrant active-intensity bearing estimation */
    const double test_az[4] = {35.0, 140.0, 225.0, 315.0};
    const double deg_to_rad = 3.14159265358979323846 / 180.0;
    int32_t p_buf[256];
    int32_t vx_buf[256];
    int32_t vy_buf[256];
    int32_t vz_buf[256];
    for (int q = 0; q < 4; ++q) {
        const double az_r = test_az[q] * deg_to_rad;
        const double el_r = 15.0 * deg_to_rad;
        const double ux = cos(el_r) * sin(az_r);
        const double uy = cos(el_r) * cos(az_r);
        const double uz = sin(el_r);
        for (size_t i = 0u; i < 256u; ++i) {
            const double wave = 10000.0 * sin(6.28318530717958647692 * 200.0 * ((double)i / 4000.0));
            p_buf[i] = (int32_t)wave;
            vx_buf[i] = (int32_t)(-wave * ux);
            vy_buf[i] = (int32_t)(-wave * uy);
            vz_buf[i] = (int32_t)(-wave * uz);
        }
        mariphony_edge_bearing_t brg;
        assert(mariphony_edge_estimate_bearing(p_buf, vx_buf, vy_buf, vz_buf, 256u, &brg));
        double err = fabs((double)brg.azimuth_deg - test_az[q]);
        if (err > 180.0) err = 360.0 - err;
        assert(err < 0.5);
        assert(fabs((double)brg.elevation_deg - 15.0) < 0.5);
    }

    printf("test_edge_runner: ALL PASSED\n");
    return 0;
}
