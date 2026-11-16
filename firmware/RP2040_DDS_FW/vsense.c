#include "vsense.h"

void vsense_block(const uint16_t *samples, unsigned pairs, vsense_reading_t *out) {
    for (unsigned ch = 0; ch < VSENSE_CHANNELS; ++ch) {
        /* Second-largest and second-smallest sample: one glitched conversion cannot set the peak. */
        uint16_t hi1 = 0, hi2 = 0, lo1 = 0xFFFF, lo2 = 0xFFFF;
        uint32_t sum = 0;
        for (unsigned i = 0; i < pairs; ++i) {
            uint16_t v = samples[i * VSENSE_CHANNELS + ch] & 0x0FFF;
            sum += v;
            if (v > hi1) { hi2 = hi1; hi1 = v; } else if (v > hi2) hi2 = v;
            if (v < lo1) { lo2 = lo1; lo1 = v; } else if (v < lo2) lo2 = v;
        }
        if (pairs < 4 || sum / pairs < VSENSE_MIN_MEAN_COUNTS) {
            out->peak_mV[ch] = VSENSE_INVALID_MV;
            continue;
        }
        uint32_t span = hi2 > lo2 ? (uint32_t)(hi2 - lo2) : 0;        /* peak-to-peak, counts */
        uint32_t mV = span * VSENSE_UV_PER_COUNT / 2000UL;            /* half of it, in millivolts */
        out->peak_mV[ch] = mV >= VSENSE_INVALID_MV ? VSENSE_INVALID_MV - 1U : (uint16_t)mV;
    }
}

vsense_verdict_t vsense_judge(vsense_monitor_t *m, uint16_t peak_mV, uint16_t current_uA, bool driving) {
    if (!driving) { m->open_count = m->invalid_count = 0; return VSENSE_OK; }
    if (peak_mV == VSENSE_INVALID_MV) {
        m->open_count = 0;
        if (m->invalid_count < VSENSE_TRIP_WINDOWS) ++m->invalid_count;
        return m->invalid_count >= VSENSE_TRIP_WINDOWS ? VSENSE_NO_SIGNAL : VSENSE_OK;
    }
    m->invalid_count = 0;
    if (current_uA >= VSENSE_MIN_CURRENT_UA && peak_mV >= VSENSE_OPEN_MV) {
        if (m->open_count < VSENSE_TRIP_WINDOWS) ++m->open_count;
    } else m->open_count = 0;
    return m->open_count >= VSENSE_TRIP_WINDOWS ? VSENSE_OPEN : VSENSE_OK;
}

uint32_t vsense_impedance_ohm(uint16_t peak_mV, uint16_t current_uA) {
    if (peak_mV == VSENSE_INVALID_MV || current_uA < VSENSE_MIN_CURRENT_UA) return 0;
    return (uint32_t)peak_mV * 1000UL / current_uA;
}
