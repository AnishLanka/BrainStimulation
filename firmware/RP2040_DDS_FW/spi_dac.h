#pragma once
#include <stdint.h>
#include <stdbool.h>
/* Two DAC8830s on one SPI bus, streamed interleaved (see DDS_CHANNELS in dds_state.h). */
void spi_dac_init(void);            /* Both DACs to midpoint as soon as SPI is available. */
bool spi_dac_iso_fault(unsigned ch); /* That channel's ISOW7741 EN/FLT is low. */
void spi_dac_stream_start(void);
/* Refill whichever DMA buffer just finished. Arrays are indexed by channel. */
bool spi_dac_stream_service(const uint32_t *phase_inc, const uint16_t *const *lut, const uint32_t *scale);
bool spi_dac_stream_zero(unsigned ch);
uint32_t spi_dac_stream_max_scale(unsigned ch);
