/* ADC capture for the electrode-voltage sense inputs. Not compiled in the host tests.
 * The ADC free-runs round-robin over ADC0/ADC1 (GP26/GP27) at its full 500 kS/s, so each
 * channel is sampled at 250 kS/s. One DMA transfer fills a capture; the main loop, which
 * wakes once per DAC block (~0.8 ms), processes a finished capture and starts the next. */
#include "vsense.h"
#include "dds_state.h"
#include "hardware/adc.h"
#include "hardware/dma.h"

static uint16_t capture[VSENSE_PAIRS * VSENSE_CHANNELS];
static int dma_ch = -1;

static void start_capture(void) {
    adc_run(false);
    adc_fifo_drain();
    adc_select_input(0);                       /* every capture starts on ADC0, then ADC1 */
    dma_channel_config_t c = dma_channel_get_default_config((uint)dma_ch);
    channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
    channel_config_set_read_increment(&c, false);
    channel_config_set_write_increment(&c, true);
    channel_config_set_dreq(&c, DREQ_ADC);
    dma_channel_configure((uint)dma_ch, &c, capture, &adc_hw->fifo, VSENSE_PAIRS * VSENSE_CHANNELS, true);
    adc_run(true);
}

void vsense_hw_init(void) {
    adc_init();
    adc_gpio_init(VSENSE_ADC_PIN_1);
    adc_gpio_init(VSENSE_ADC_PIN_2);
    adc_set_round_robin(0x03);                 /* ADC0 and ADC1 */
    adc_fifo_setup(true, true, 1, false, false);
    adc_set_clkdiv(0);                         /* fastest: 96 ADC clocks per conversion */
    dma_ch = dma_claim_unused_channel(true);
    start_capture();
}

bool vsense_hw_poll(vsense_reading_t *out) {
    if (dma_ch < 0 || dma_channel_is_busy((uint)dma_ch)) return false;
    vsense_block(capture, VSENSE_PAIRS, out);
    start_capture();
    return true;
}
