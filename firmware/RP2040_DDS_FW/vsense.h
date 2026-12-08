#pragma once
#include <stdint.h>
#include <stdbool.h>
/* Electrode-voltage sense (Motherboard Rev C, 2026-11-16 build). Each channel's electrode
 * voltage is divided 34.33:1 (1 M / 30 k), passed through an AMC0330R isolation amplifier
 * (single-ended output, gain REFIN / 2 / 1.28 = 1.289 with REFIN = the Pico's 3.3 V) and
 * read by the Pico ADC:
 *     ADC volts = 1.65 + 0.03755 x electrode volts      (linear to +/-34 V, clips near 44 V)
 * One 12-bit count is therefore 3.3 V / 4096 / 0.03755 = 21.458 mV at the electrodes.
 * Boards built with the earlier AMC1350 + 150 k divider need 34138 here instead. */
#define VSENSE_CHANNELS 2U
#define VSENSE_UV_PER_COUNT 21458UL
#define VSENSE_PAIRS 1024U             /* samples per channel in one capture: 4.1 ms, two cycles at 500 Hz */
#define VSENSE_INVALID_MV 0xFFFFU      /* reported when the sense amplifier is not powered */
/* A live channel idles at 1.65 V (2048 counts). Below this mean the reading is not trusted:
 * it catches an amplifier with no low-side supply, a missing chip or a shorted ADC pin.
 * It does NOT catch a missing isolated (channel-side) supply: the AMC0330R then drives its
 * output to REFIN / 2, which looks the same as 0 V at the electrodes. */
#define VSENSE_MIN_MEAN_COUNTS 620U
/* Open-electrode / over-voltage rule. The Howland is a current source, so with an
 * electrode off the voltage runs to the rail. Anything above this peak while current is
 * commanded is treated as "electrode disconnected" (and is above the 30 V port limit). */
#define VSENSE_OPEN_MV 31000U
#define VSENSE_MIN_CURRENT_UA 100U     /* below this an open circuit cannot be told from a small load */
#define VSENSE_TRIP_WINDOWS 12U        /* consecutive captures (about 60 ms) before the fault latches */

typedef struct {
    uint16_t peak_mV[VSENSE_CHANNELS]; /* electrode peak voltage, or VSENSE_INVALID_MV */
} vsense_reading_t;
typedef struct { uint8_t open_count, invalid_count; } vsense_monitor_t;
typedef enum { VSENSE_OK, VSENSE_OPEN, VSENSE_NO_SIGNAL } vsense_verdict_t;

/* Pure maths, shared with the host tests. `samples` holds interleaved ADC0, ADC1 pairs. */
void vsense_block(const uint16_t *samples, unsigned pairs, vsense_reading_t *out);
/* Feed one reading of the streamed channel; returns the debounced verdict. */
vsense_verdict_t vsense_judge(vsense_monitor_t *m, uint16_t peak_mV, uint16_t current_uA, bool driving);
/* Impedance magnitude in ohms from peak voltage and peak current; 0 when it cannot be known. */
uint32_t vsense_impedance_ohm(uint16_t peak_mV, uint16_t current_uA);

/* Hardware capture (vsense_hw.c). poll() returns true when a fresh reading was written. */
void vsense_hw_init(void);
bool vsense_hw_poll(vsense_reading_t *out);
