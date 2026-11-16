#include "dds_state.h"
#include "pico/critical_section.h"
/* The lock covers only struct copies, never DDS sample generation or I/O.
 * IRQ-safe lock prevents Core 1's I2C ISR interrupting its own lock holder. */
static critical_section_t lock;
static dds_request_t request[DDS_CHANNELS];
static dds_status_t status[DDS_CHANNELS];
void dds_shared_init(void) {
    critical_section_init(&lock);
    for (unsigned ch = 0; ch < DDS_CHANNELS; ++ch) request[ch].freq_mHz = status[ch].freq_mHz = DEFAULT_FREQ_MHZ;
}
void dds_request_read(unsigned ch, dds_request_t *out) {
    critical_section_enter_blocking(&lock); *out = request[ch]; critical_section_exit(&lock);
}
void dds_request_write(unsigned ch, const dds_request_t *in) {
    critical_section_enter_blocking(&lock); request[ch] = *in; critical_section_exit(&lock);
}
void dds_status_read(unsigned ch, dds_status_t *out) {
    critical_section_enter_blocking(&lock); *out = status[ch]; critical_section_exit(&lock);
}
void dds_status_write(unsigned ch, const dds_status_t *in) {
    critical_section_enter_blocking(&lock); status[ch] = *in; critical_section_exit(&lock);
}
