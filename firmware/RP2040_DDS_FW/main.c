#include "pico/stdlib.h"
#include "pico/multicore.h"
#include "hardware/clocks.h"
#include "hardware/watchdog.h"
#include "dds_state.h"
#include "spi_dac.h"
#include "i2c_slave.h"
#include "vsense.h"

typedef struct { uint32_t freq_mHz, gain_q16; } correction_t;
/* TODO: populate ONLY after bench calibration. The corrected scale is capped at the
 * scale for DAC_IOUT_MAX_UA, so a gain > 1 cannot command more than 5 mA. */
static const correction_t correction[] = {
    {500000, AMP_Q16_ONE}, {1000000, AMP_Q16_ONE},
    {10000000, AMP_Q16_ONE}, {20000000, AMP_Q16_ONE},
    {30000000, AMP_Q16_ONE}
};
static uint32_t corrected_scale(const dds_request_t *r) {
    uint32_t gain = correction[0].gain_q16;
    for (unsigned i = 1; i < sizeof(correction)/sizeof(correction[0]); ++i) {
        if (r->freq_mHz <= correction[i].freq_mHz) {
            int64_t delta = (int64_t)correction[i].gain_q16 - correction[i-1].gain_q16;
            gain = correction[i-1].gain_q16 + delta * (r->freq_mHz - correction[i-1].freq_mHz) /
                   (correction[i].freq_mHz - correction[i-1].freq_mHz);
            break;
        }
        gain = correction[i].gain_q16;
    }
    uint64_t scale = (uint64_t)calc_amp_scale(r->amplitude_uA) * gain / AMP_Q16_ONE;
    uint32_t limit = calc_amp_scale(DAC_IOUT_MAX_UA);
    return scale > limit ? limit : (uint32_t)scale;
}
static void core1_entry(void) {
    app_i2c_slave_init(); /* IRQ belongs to Core 1, not the DDS core. */
    i2c_slave_task();
}

/* Everything one output channel owns. The two channels are independent: each has its own
 * request, ramp, state machine, faults and electrode monitor; they share only the SPI
 * stream and the watchdog. */
typedef struct {
    uint out_pin, dummy_pin;
    output_state_t state;
    uint8_t fault;
    uint32_t scale, state_since, ramp_since, live_freq, freq_since, seen_stop, seen_reset;
    bool stopping, pending_reset;
    vsense_monitor_t monitor;
    dds_request_t request;
} channel_t;

static uint8_t switches(const channel_t *c) {
    return (gpio_get(c->out_pin) ? SWITCH_OUT : 0) | (gpio_get(c->dummy_pin) ? SWITCH_DUMMY : 0);
}

/* Advance one channel's state machine and ramp; leaves the amplitude to emit in c->scale. */
static void channel_step(channel_t *c, unsigned ch, uint32_t now) {
    dds_request_t *request = &c->request;
    dds_request_read(ch, request);
    if (request->reset_generation != c->seen_reset) {
        c->seen_reset = request->reset_generation; c->pending_reset = true;
    }
    if (request->stop_generation != c->seen_stop) {
        c->seen_stop = request->stop_generation;
        c->stopping = c->state != OUTPUT_OFF;
    }
    if (c->state != OUTPUT_OFF &&
        (uint32_t)(now - request->last_command_us) >= COMMAND_TIMEOUT_US) {
        c->fault |= FAULT_COMM_TIMEOUT;
        c->stopping = true;
    }
    /* ISOW7741 EN/FLT low means the isolated DAC rail is not trusted. Only
     * latch while current could flow; at boot the line may still be settling. */
    bool iso_fault = spi_dac_iso_fault(ch);
    if (c->state != OUTPUT_OFF && iso_fault) {
        c->fault |= FAULT_ISO_SUPPLY;
        c->stopping = true;
    }
    if (!request->enabled && c->state != OUTPUT_OFF) c->stopping = true;
    if (c->stopping && c->state != OUTPUT_DISCONNECT) c->state = OUTPUT_RAMP_DOWN;
    /* Frequency may jump only while no current flows; otherwise it slews.
     * Bounded catch-up after a stall; stale credit is dropped (slower is safe). */
    uint32_t freq_target = clamp_freq_mHz(request->freq_mHz);
    if (c->scale == 0 || c->live_freq == freq_target) {
        c->live_freq = freq_target; c->freq_since = now;
    } else {
        for (unsigned i = 0; i < 4 && (uint32_t)(now - c->freq_since) >= FREQ_SLEW_STEP_US; ++i) {
            c->live_freq = slew_freq_mHz(c->live_freq, freq_target);
            c->freq_since += FREQ_SLEW_STEP_US;
        }
        if ((uint32_t)(now - c->freq_since) >= FREQ_SLEW_STEP_US) c->freq_since = now;
    }
    dds_request_t live_request = *request;
    live_request.freq_mHz = c->live_freq; /* calibration gain follows the emitted frequency */
    uint32_t target = 0;
    switch (c->state) {
    case OUTPUT_OFF:
        if (c->pending_reset) { c->fault = 0; c->pending_reset = false; }
        if (request->enabled && !c->fault && !c->stopping && !iso_fault) {
            gpio_put(c->dummy_pin, 1);
            c->state = OUTPUT_PRECHARGE; c->state_since = now;
        }
        break;
    case OUTPUT_PRECHARGE:
        if ((uint32_t)(now - c->state_since) >= PRECHARGE_US && spi_dac_stream_zero(ch)) {
            gpio_put(c->out_pin, 1); /* zero DAC amplitude confirmed */
            c->state = OUTPUT_CONNECT; c->state_since = now;
        }
        break;
    case OUTPUT_CONNECT:
        if ((uint32_t)(now - c->state_since) >= CONNECT_US) {
            gpio_put(c->dummy_pin, 0); c->state = OUTPUT_RAMP_UP;
        }
        break;
    case OUTPUT_RAMP_UP:
    case OUTPUT_ACTIVE:
        target = corrected_scale(&live_request);
        c->state = c->scale == target ? OUTPUT_ACTIVE : OUTPUT_RAMP_UP;
        break;
    case OUTPUT_RAMP_DOWN:
        if (c->scale == 0 && spi_dac_stream_zero(ch)) {
            gpio_put(c->dummy_pin, 1);
            /* Hold dummy on before opening OUT, honoring switch delays. */
            c->state = OUTPUT_DISCONNECT; c->state_since = now;
        }
        break;
    case OUTPUT_DISCONNECT:
        if ((uint32_t)(now - c->state_since) >= DISCONNECT_US) {
            gpio_put(c->out_pin, 0);
        }
        if ((uint32_t)(now - c->state_since) >= 2UL * DISCONNECT_US) {
            gpio_put(c->dummy_pin, 0); c->state = OUTPUT_OFF; c->stopping = false;
            /* A disable supersedes any intervening ON until fully OFF.
             * The ESP32 will not re-enable during its shutdown sequence. */
        }
        break;
    }
    /* Timer-based ramp, no credit accumulated while already at target. */
    if (c->scale == target) c->ramp_since = now;
    else {
        uint32_t steps = (uint32_t)(now - c->ramp_since) / RAMP_STEP_US;
        if (steps) {
            uint32_t distance = c->scale > target ? c->scale - target : target - c->scale;
            if (steps > distance) steps = distance;
            c->scale = c->scale < target ? c->scale + steps : c->scale - steps;
            c->ramp_since += steps * RAMP_STEP_US;
        }
    }
}

int main(void) {
    /* First operations in main, including watchdog reboot: switches off. */
    static channel_t chan[DDS_CHANNELS] = {
        { .out_pin = OUT_EN_PIN, .dummy_pin = DUMMY_EN_PIN },
        { .out_pin = OUT_EN2_PIN, .dummy_pin = DUMMY_EN2_PIN },
    };
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
        gpio_init(chan[ch].out_pin); gpio_put(chan[ch].out_pin, 0); gpio_set_dir(chan[ch].out_pin, GPIO_OUT);
        gpio_init(chan[ch].dummy_pin); gpio_put(chan[ch].dummy_pin, 0); gpio_set_dir(chan[ch].dummy_pin, GPIO_OUT);
    }
    set_sys_clock_khz(SYS_CLOCK_KHZ, true);
    spi_dac_init(); /* Both DACs at 32768 as soon as SPI is available. */
    bool watchdog_reset = watchdog_caused_reboot();
    dds_shared_init();
    dds_tables_init();
    multicore_launch_core1(core1_entry);
    spi_dac_stream_start();
    vsense_hw_init();
    watchdog_enable(WATCHDOG_TIMEOUT_MS, false);
    uint32_t start = time_us_32();
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
        chan[ch].state = OUTPUT_OFF;
        chan[ch].fault = watchdog_reset ? FAULT_WATCHDOG : 0;
        chan[ch].state_since = chan[ch].ramp_since = chan[ch].freq_since = start;
        chan[ch].live_freq = DEFAULT_FREQ_MHZ;
    }
    vsense_reading_t sense = { .peak_mV = { VSENSE_INVALID_MV, VSENSE_INVALID_MV } };
    for (;;) {
        uint32_t now = time_us_32();
        uint32_t inc[DDS_CHANNELS], scale[DDS_CHANNELS];
        const uint16_t *lut[DDS_CHANNELS];
        for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
            channel_step(&chan[ch], ch, now);
            inc[ch] = calc_phase_inc(chan[ch].live_freq);
            lut[ch] = lut_table[chan[ch].request.waveform];
            scale[ch] = chan[ch].scale;
        }
        if (!spi_dac_stream_service(inc, lut, scale)) {
            /* Timing is no longer trustworthy on either channel. Publish the fault, then
             * allow the watchdog to reset into disconnected switches and midpoint.
             * A hardware/CPU failure cannot guarantee a controlled ramp. */
            for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
                channel_t *c = &chan[ch];
                dds_status_t failed = { .freq_mHz = c->request.freq_mHz,
                    .amplitude_uA = c->request.amplitude_uA, .current_uA = DAC_IOUT_MAX_UA,
                    .waveform = c->request.waveform, .fault = c->fault | FAULT_STREAM, .state = c->state,
                    .switches = switches(c), .vpeak_mV = { VSENSE_INVALID_MV, VSENSE_INVALID_MV } };
                dds_status_write(ch, &failed);
            }
            for (;;) __wfi();
        }
        bool fresh = vsense_hw_poll(&sense);
        for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
            channel_t *c = &chan[ch];
            uint32_t live_scale = spi_dac_stream_max_scale(ch);
            if (c->scale > live_scale) live_scale = c->scale;
            uint16_t current_uA = (uint16_t)(((uint64_t)live_scale * DAC_FULL_SCALE_UA + AMP_Q16_ONE - 1) / AMP_Q16_ONE);
            /* Electrode check on each fresh capture. Only judged while this channel is being
             * driven up or held; a trip ramps down like any other fault and latches until RESET. */
            if (fresh) {
                bool driving = c->state == OUTPUT_RAMP_UP || c->state == OUTPUT_ACTIVE;
                switch (vsense_judge(&c->monitor, sense.peak_mV[ch], current_uA, driving)) {
                case VSENSE_OPEN: c->fault |= FAULT_ELECTRODE; c->stopping = true; break;
                case VSENSE_NO_SIGNAL: if (VSENSE_REQUIRED) { c->fault |= FAULT_SENSE; c->stopping = true; } break;
                default: break;
                }
            }
            dds_status_t status = {
                .freq_mHz = c->request.freq_mHz, .amplitude_uA = c->request.amplitude_uA,
                .current_uA = current_uA, .waveform = c->request.waveform,
                .enabled = c->request.enabled && !c->stopping && !c->fault,
                .fault = c->fault, .state = c->state, .switches = switches(c),
                /* [0] is always this channel's own electrode voltage, [1] the other channel's. */
                .vpeak_mV = { sense.peak_mV[ch], sense.peak_mV[ch ^ 1U] }
            };
            dds_status_write(ch, &status);
        }
        watchdog_update();
        /* One wake per DMA block (~819 us), no busy-loop/per-sample blocking. */
        __wfe();
    }
}
