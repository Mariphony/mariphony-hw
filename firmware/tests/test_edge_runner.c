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

    printf("test_edge_runner: ALL PASSED\n");
    return 0;
}
