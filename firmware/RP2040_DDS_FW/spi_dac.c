#include "hardware/sync.h"
#include "spi_dac.h"
#include "dds_state.h"
#include "hardware/spi.h"
#include "hardware/dma.h"
#include "hardware/pio.h"
#include "hardware/clocks.h"
#include "hardware/irq.h"
#include "pico/stdlib.h"
#include "dac_sync.pio.h"

static uint16_t buffers[2][DMA_WORDS];          /* two DMA buffers, each interleaved ch0, ch1, ch0, ... */
static uint32_t buffer_scale[2][DDS_CHANNELS];
static int dma_ch[2], timer_id;
static uint sync_sm;
static uint32_t phase[DDS_CHANNELS];
static volatile uint32_t completed;
static bool stream_failed;
static uint32_t zero_since[DDS_CHANNELS];
static const uint cs_pins[DDS_CHANNELS] = {DAC_CS_PIN, DAC_CS2_PIN};
static const uint flt_pins[DDS_CHANNELS] = {DAC_FLT_PIN, DAC_FLT2_PIN};

/* DAC8830 wire format: one 16-bit code, MSB first, sampled on rising SCLK,
 * loaded into the DAC on the CS rising edge. spi_write16_blocking returns only
 * after the serializer is idle, so CS rises after the last bit. */
static void write_code(uint cs_pin, uint16_t code) {
    gpio_put(cs_pin, 0);
    spi_write16_blocking(spi0, &code, 1);
    gpio_put(cs_pin, 1);
}
static void cs_init(uint pin) { gpio_init(pin); gpio_put(pin, 1); gpio_set_dir(pin, GPIO_OUT); }
static void flt_init(uint pin) { gpio_init(pin); gpio_set_dir(pin, GPIO_IN); gpio_disable_pulls(pin); }
void spi_dac_init(void) {
    spi_init(spi0, SPI_BAUD_HZ);
    spi_set_format(spi0, SPI_WORD_BITS, SPI_CPOL_0, SPI_CPHA_0, SPI_MSB_FIRST);
    gpio_set_function(SPI_SCK_PIN, GPIO_FUNC_SPI);
    gpio_set_function(SPI_MOSI_PIN, GPIO_FUNC_SPI);
    /* Both DACs reset to code 0, which is -VREF on the bipolar output stage, so both are
     * written to midpoint first. This is not a startup inhibit; hardware must hold the
     * output off until rails are valid and this write has landed. */
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
        cs_init(cs_pins[ch]);
        flt_init(flt_pins[ch]); /* ISOW7741 EN/FLT has an external 10k pull-up; never drive it. */
    }
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) write_code(cs_pins[ch], DAC_MIDPOINT);
}
bool spi_dac_iso_fault(unsigned ch) { return !gpio_get(flt_pins[ch]); }

static void __not_in_flash_func(fill)(unsigned b, const uint32_t *inc, const uint16_t *const *lut, const uint32_t *scale) {
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
        uint32_t ph = phase[ch], step = inc[ch], gain = scale[ch];
        const uint16_t *table = lut[ch];
        uint16_t *dst = &buffers[b][ch];
        for (unsigned i = 0; i < DMA_SAMPLES; ++i) {
            ph += step;
            dst[i * DDS_CHANNELS] = scale_sample(table[ph >> LUT_SHIFT], gain);
        }
        phase[ch] = ph;
        buffer_scale[b][ch] = gain;
    }
}
static void __isr dma_done(void) {
    uint32_t mask = (1u << dma_ch[0]) | (1u << dma_ch[1]);
    uint32_t pending = dma_hw->ints0 & mask;
    dma_hw->ints0 = pending;
    if (pending & (1u << dma_ch[0])) completed |= 1u;
    if (pending & (1u << dma_ch[1])) completed |= 2u;
    __sev();
}
void spi_dac_stream_start(void) {
    /* The hardware timer delivers one 16-bit word every 1.6 us at 125 MHz, alternating
     * channels. SPI drains each word in about 1 us, leaving room for CS framing. */
    hard_assert(clock_get_hz(clk_sys) == SYS_CLOCK_KHZ * 1000UL);
    sync_sm = pio_claim_unused_sm(pio0, true);
    uint offset = pio_add_program(pio0, &dac_sync_program);
    pio_sm_config cfg = dac_sync_program_get_default_config(offset);
    sm_config_set_in_pins(&cfg, SPI_SCK_PIN);
    sm_config_set_set_pins(&cfg, DAC_CS_PIN, DDS_CHANNELS);
    pio_sm_init(pio0, sync_sm, offset, &cfg);
    /* Both chip selects high before PIO takes the pins, so no DAC sees a false frame. */
    pio_sm_set_pins_with_mask(pio0, sync_sm, 3u << DAC_CS_PIN, 3u << DAC_CS_PIN);
    pio_sm_set_consecutive_pindirs(pio0, sync_sm, DAC_CS_PIN, DDS_CHANNELS, true);
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) pio_gpio_init(pio0, cs_pins[ch]);
    pio_sm_set_enabled(pio0, sync_sm, true);
    static const uint32_t no_inc[DDS_CHANNELS], no_scale[DDS_CHANNELS];
    const uint16_t *idle[DDS_CHANNELS] = {lut_table[WAVE_SINE], lut_table[WAVE_SINE]};
    fill(0, no_inc, idle, no_scale); fill(1, no_inc, idle, no_scale);
    dma_ch[0] = dma_claim_unused_channel(true);
    dma_ch[1] = dma_claim_unused_channel(true);
    timer_id = dma_claim_unused_timer(true);
    dma_timer_set_fraction(timer_id, 1, DMA_TIMER_DENOM);
    for (unsigned b = 0; b < 2; ++b) {
        dma_channel_config c = dma_channel_get_default_config(dma_ch[b]);
        channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
        channel_config_set_read_increment(&c, true);
        channel_config_set_write_increment(&c, false);
        channel_config_set_dreq(&c, dma_get_timer_dreq(timer_id));
        channel_config_set_chain_to(&c, dma_ch[b ^ 1]);
        dma_channel_configure(dma_ch[b], &c, &spi_get_hw(spi0)->dr, buffers[b], DMA_WORDS, false);
        dma_channel_set_irq0_enabled(dma_ch[b], true);
    }
    irq_set_exclusive_handler(DMA_IRQ_0, dma_done);
    irq_set_enabled(DMA_IRQ_0, true);
    dma_start_channel_mask(1u << dma_ch[0]);
}
bool spi_dac_stream_service(const uint32_t *inc, const uint16_t *const *lut, const uint32_t *scale) {
    uint32_t irq_state = save_and_disable_interrupts();
    uint32_t done = completed;
    completed = 0;
    restore_interrupts(irq_state);
    /* Never replay a stale buffer after a missed refill deadline.
     * Leave the DACs holding their last codes; main stops petting the watchdog. */
    if (done == 3u || (done && !dma_channel_is_busy(dma_ch[0]) && !dma_channel_is_busy(dma_ch[1]))) {
        stream_failed = true;
    }
    if (stream_failed) return false;
    for (unsigned b = 0; b < 2; ++b) {
        if (!(done & (1u << b))) continue;
        fill(b, inc, lut, scale); /* only write the completed/inactive buffer */
        if (!dma_channel_is_busy(dma_ch[b ^ 1])) { stream_failed = true; return false; }
        dma_channel_set_read_addr(dma_ch[b], buffers[b], false);
        dma_channel_set_trans_count(dma_ch[b], DMA_WORDS, false);
    }
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) {
        if (scale[ch] || buffer_scale[0][ch] || buffer_scale[1][ch]) zero_since[ch] = 0;
        else if (!zero_since[ch]) zero_since[ch] = time_us_32() | 1u;
    }
    return true;
}
bool spi_dac_stream_zero(unsigned ch) {
    return !stream_failed && zero_since[ch] && (uint32_t)(time_us_32() - zero_since[ch]) >= DAC_DRAIN_US;
}
uint32_t spi_dac_stream_max_scale(unsigned ch) {
    return buffer_scale[0][ch] > buffer_scale[1][ch] ? buffer_scale[0][ch] : buffer_scale[1][ch];
}
