#pragma once
#include <stdint.h>
#include <stdbool.h>
#include "dds_tables.h"

/* Timing, wire format and board constants: single source of truth. */
#define SAMPLE_RATE_HZ 312500UL
#define FREQ_MIN_HZ 500UL
#define FREQ_MAX_HZ 30000UL
#define DEFAULT_FREQ_MHZ 1000000UL
#define DAC_IOUT_MAX_UA 5000U /* highest current the firmware will command */
/* Howland sense resistance R4 + R13. Design value is 330 + 330 = 660 ohm (5.0 mA at full DAC swing).
 * Boards built with 300 + 300 = 600 ohm deliver 5.5 mA at full swing, so the firmware scales the
 * command down and the 5 mA ceiling is enforced here, not by the hardware. Must match the boards. */
#define HOWLAND_SENSE_OHM 600U
#define DAC_REFERENCE_MV 3300U /* DAC8830 VREF = isolated 3.3 V rail (3.135-3.465 V), nominal only */
#define DAC_MIDPOINT 32768U
#define AMP_Q16_ONE 65536UL
#define DAC_FULL_SCALE_UA (DAC_REFERENCE_MV * 1000U / HOWLAND_SENSE_OHM) /* current at full DAC swing */
#define RAMP_UA_PER_SEC 95UL
#define RAMP_STEP_US ((DAC_FULL_SCALE_UA * 1000000ULL + AMP_Q16_ONE * RAMP_UA_PER_SEC - 1) / (AMP_Q16_ONE * RAMP_UA_PER_SEC))
#define FREQ_SLEW_STEP_US 1000UL
#define FREQ_SLEW_SHIFT 10U /* 1/1024 per ms: about 1.4 octaves/s while current flows */
#define PRECHARGE_US 1000000UL
#define CONNECT_US 10000UL
#define DISCONNECT_US 10000UL /* TODO: confirm PhotoMOS release time. */
#define COMMAND_TIMEOUT_US 3000000UL /* TODO: confirm 3 s timeout. */
#define WATCHDOG_TIMEOUT_MS 500U
#define DDS_CONTROL_US 1000UL
#define SYS_CLOCK_KHZ 125000UL
/* DAC8830 (Signal Generator Rev C): one bare 16-bit code per sample, MSB first,
 * sampled on rising SCLK (SPI mode 0), loaded on the CS rising edge. No command
 * or power-down bits exist. The PL022 divides 125 MHz down to 15.625 MHz for a
 * 20 MHz request; the DAC allows 50 MHz and the ISOW7741 100 Mbps. */
#define SPI_BAUD_HZ 20000000UL
#define SPI_WORD_BITS 16U
/* Two channels (2026-11-13). A Signal Generator board carries two DACs on one SPI bus,
 * so the stream interleaves them: channel 0's word, then channel 1's, each framed by its
 * own chip-select. Every channel still gets SAMPLE_RATE_HZ samples per second; the SPI
 * word rate is twice that (one word every 1.6 us, each taking 1.024 us on the wire). */
#define DDS_CHANNELS 2U
#define DMA_SAMPLES 256U
#define DMA_WORDS (DMA_SAMPLES * DDS_CHANNELS) /* one SPI word per channel per sample */
#define DMA_TIMER_DENOM (SYS_CLOCK_KHZ * 1000UL / (SAMPLE_RATE_HZ * DDS_CHANNELS))
#define DAC_DRAIN_US 100UL /* More than SPI FIFO + serializer latency. */
/* Raspberry Pi Pico 2 W GPIO. The Rev C signal board exposes two channels on
 * J1/J2 (pins: 04 SCLK, 05 MOSI shared; 06 CS and 07 EN/FLT per channel).
 * Board-side MCU pins are symbolic in the Rev C release; these are the firmware
 * assignments and must match the harness wiring. */
#define SPI_SCK_PIN 2U   /* J1.04 / J2.04 SPI_SCLK_SYS */
#define SPI_MOSI_PIN 3U  /* J1.05 / J2.05 SPI_MOSI_SYS */
#define DAC_CS_PIN 4U    /* J1.06 SPI_CS_SYS: channel 0, CS framed by PIO */
#define DAC_CS2_PIN 5U   /* J2.06 SPI_CS_SYS_2: channel 1, CS framed by the same PIO program (must be DAC_CS_PIN + 1) */
#define DAC_FLT_PIN 8U   /* J1.07 FAULT_TO_PICO: ISOW7741 EN/FLT, 10k pull-up, low = fault; input only */
#define DAC_FLT2_PIN 9U  /* J2.07 FAULT_TO_PICO_2: same for channel 1 */
/* TODO: Rev C has no PhotoMOS. Output disconnect is the monitor core's two-pole
 * relay, driven through the ADC board host header J201 (RUN, ARM edge,
 * HEARTBEAT out; FAULT_OK in; UART). The DUMMY->OUT precharge sequence below
 * therefore has no hardware behind it yet; these pins are placeholders until
 * the controller side of that interface is assigned (docs/RevC_Release/
 * Integration_Guide.html, "Primary-side controller interface"). */
#define OUT_EN_PIN 0U     /* Motherboard Rev C (2026-11-13): drives channel 0's enable optocoupler. High = OPA462 on;
                           * low or floating = output stage off (10k pull-down on E/D). DUMMY_EN is still unconnected. */
#define DUMMY_EN_PIN 1U
#define OUT_EN2_PIN 14U   /* channel 1: enable optocoupler on Motherboard Rev C, same polarity; DUMMY_EN2 unconnected */
#define DUMMY_EN2_PIN 15U
/* GP23/24/25/29 belong to the CYW43 radio on the Pico 2 W and are not on the header. */
#define RADIO_PIN(p) ((p) == 23 || (p) == 24 || (p) == 25 || (p) == 29)
#define I2C_SDA_PIN 6U    /* I2C1: channel 0, answers at the board address */
#define I2C_SCL_PIN 7U
/* Channel 1 is a second I2C slave (I2C0) on the same two bus wires, answering at the board
 * address + 1. The ESP32 therefore still sees one card per channel (0x50..0x53) and needed
 * no protocol change. Motherboard Rev C ties GP20/GP21 to the same SDA/SCL as GP6/GP7. */
#define I2C2_SDA_PIN 20U
#define I2C2_SCL_PIN 21U
#define I2C_BAUDRATE 100000UL
#define I2C_BASE_ADDR 0x50U
/* Address links moved off the ADC pins for Motherboard Rev C (2026-11-13): GP26/GP27 are
 * now the isolated electrode-voltage sense inputs (ADC0 = first channel, ADC1 = second). */
#define ADDR_PIN_0 16U
#define ADDR_PIN_1 17U
#define ADDR_PIN_2 18U
#define VSENSE_ADC_PIN_1 26U /* ADC0: 1.65 V + 0.03755 x electrode volts, channel on J1/J3 */
#define VSENSE_ADC_PIN_2 27U /* ADC1: same, channel on J2/J4 */
/* 1 = a missing sense signal while driving is a fault. Set 0 only for bench work on a
 * board without the sense amplifier fitted; disconnect detection is then off. */
#define VSENSE_REQUIRED 1
#define ADDR_SETTLE_US 10U
#define RX_BUF_SIZE 16U
/* GET_STATUS v3 (2026-11-13): v2 plus the two electrode peak voltages before the magic byte. */
#define STATUS_BYTES 19U
#define STATUS_VERSION 3U
#define STATUS_MAGIC 0xA5U
#define SWITCH_OUT 1U
#define SWITCH_DUMMY 2U
#define DDS_CMD_SET_FREQ 0x01U
#define DDS_CMD_SET_WAVEFORM 0x02U
#define DDS_CMD_SET_AMPLITUDE 0x03U
#define DDS_CMD_SET_ENABLE 0x04U
#define DDS_CMD_SET_ALL 0x05U
#define DDS_CMD_GET_STATUS 0x06U
#define DDS_CMD_RESET 0xFFU
#define FAULT_COMM_TIMEOUT 1U
#define FAULT_STREAM 2U
#define FAULT_WATCHDOG 4U
#define FAULT_ISO_SUPPLY 8U /* ISOW7741 EN/FLT asserted while current could flow */
#define FAULT_ELECTRODE 16U /* electrode voltage above the open-circuit limit: lead off or load too high */
#define FAULT_SENSE 32U     /* electrode-voltage sense has no signal while driving */

_Static_assert(DAC_IOUT_MAX_UA == 5000U, "5 mA limit required");
_Static_assert(DAC_FULL_SCALE_UA >= DAC_IOUT_MAX_UA && DAC_FULL_SCALE_UA <= 6600U, "Sense resistance out of range");
_Static_assert(DAC_FULL_SCALE_UA * 1000000ULL <= 100ULL * AMP_Q16_ONE * RAMP_STEP_US, "Ramp exceeds 100 uA/s");
_Static_assert(SAMPLE_RATE_HZ >= 10UL * FREQ_MAX_HZ, "Need 10 samples/cycle");
_Static_assert((SYS_CLOCK_KHZ * 1000UL) % SAMPLE_RATE_HZ == 0, "Exact DMA timer divider required");
_Static_assert(DMA_TIMER_DENOM <= 65535U, "DMA divider exceeds 16 bits");
_Static_assert(FREQ_MAX_HZ * 1000ULL <= (UINT64_MAX >> 32), "Phase numerator overflow");

typedef enum { OUTPUT_OFF, OUTPUT_PRECHARGE, OUTPUT_CONNECT, OUTPUT_RAMP_UP,
               OUTPUT_ACTIVE, OUTPUT_RAMP_DOWN, OUTPUT_DISCONNECT } output_state_t;
typedef struct {
    uint32_t freq_mHz;
    uint16_t amplitude_uA;
    uint8_t waveform;
    bool enabled;
    uint32_t last_command_us;
    uint32_t stop_generation;
    uint32_t reset_generation;
} dds_request_t;
typedef struct {
    uint32_t freq_mHz;
    uint16_t amplitude_uA;
    uint16_t current_uA;
    uint8_t waveform, enabled, fault, state, switches;
    uint16_t vpeak_mV[2]; /* electrode peak voltage per channel, 0xFFFF = no signal */
} dds_status_t;

static inline uint32_t clamp_freq_mHz(uint32_t v) {
    if (v < FREQ_MIN_HZ * 1000UL) return FREQ_MIN_HZ * 1000UL;
    if (v > FREQ_MAX_HZ * 1000UL) return FREQ_MAX_HZ * 1000UL;
    return v;
}
static inline uint32_t calc_phase_inc(uint32_t freq_mHz) {
    return (uint32_t)(((uint64_t)clamp_freq_mHz(freq_mHz) << 32) / (SAMPLE_RATE_HZ * 1000ULL));
}
static inline uint32_t slew_freq_mHz(uint32_t live, uint32_t target) {
    uint32_t step = live >> FREQ_SLEW_SHIFT;
    if (!step) step = 1;
    if (live < target) return target - live > step ? live + step : target;
    return live - target > step ? live - step : target;
}
static inline uint32_t calc_amp_scale(uint16_t uA) {
    if (uA > DAC_IOUT_MAX_UA) uA = DAC_IOUT_MAX_UA;
    return (uint32_t)((uint64_t)uA * AMP_Q16_ONE / DAC_FULL_SCALE_UA);
}
static inline uint16_t scale_sample(uint16_t sample, uint32_t scale) {
    /* Signed product fits int32: 32767 * 65536 = 2147418112.
     * Round magnitude symmetrically, preserving midpoint/DC symmetry. */
    int32_t v = (int32_t)sample - DAC_MIDPOINT;
    int32_t product = v * (int32_t)scale;
    int32_t scaled = product >= 0 ? product >> 16 : -((-product) >> 16);
    return (uint16_t)((int32_t)DAC_MIDPOINT + scaled);
}
void dds_shared_init(void);
void dds_request_read(unsigned ch, dds_request_t *out);
void dds_request_write(unsigned ch, const dds_request_t *request);
void dds_status_read(unsigned ch, dds_status_t *out);
void dds_status_write(unsigned ch, const dds_status_t *status);

_Static_assert(OUT_EN_PIN != DUMMY_EN_PIN && DAC_CS2_PIN == DAC_CS_PIN + 1 &&
               DAC_FLT_PIN != DAC_FLT2_PIN && OUT_EN2_PIN != DUMMY_EN2_PIN, "Output pin conflict");
_Static_assert(DDS_CHANNELS == 2U, "The stream, PIO chip-select program and I2C slaves assume two channels");
_Static_assert(!RADIO_PIN(SPI_SCK_PIN) && !RADIO_PIN(SPI_MOSI_PIN) &&
    !RADIO_PIN(DAC_CS_PIN) && !RADIO_PIN(DAC_CS2_PIN) && !RADIO_PIN(DAC_FLT_PIN) &&
    !RADIO_PIN(DAC_FLT2_PIN) && !RADIO_PIN(OUT_EN_PIN) && !RADIO_PIN(DUMMY_EN_PIN) &&
    !RADIO_PIN(I2C_SDA_PIN) && !RADIO_PIN(I2C_SCL_PIN) && !RADIO_PIN(ADDR_PIN_0) &&
    !RADIO_PIN(ADDR_PIN_1) && !RADIO_PIN(ADDR_PIN_2), "GPIO reserved for the CYW43 radio");
