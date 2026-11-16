#include "dds_state.h"
#include "spi_dac.h"
#include "vsense.h"
#include "pico/stdlib.h"
/* Host stand-ins for the Pico's shared state, DAC stream and ADC capture.
 * Channel 0 is driven by the scenario through command(); channel 1 through command2(). */
static dds_request_t req[DDS_CHANNELS];
static dds_status_t stat[DDS_CHANNELS];
static uint32_t applied[DDS_CHANNELS], applied_inc[DDS_CHANNELS];
extern void test_request(void);
void command(int enable,int amplitude,int heartbeat,int reset) {
    if (!enable && req[0].enabled) ++req[0].stop_generation;
    if (reset && !req[0].reset_generation) {++req[0].reset_generation;++req[0].stop_generation;}
    req[0].enabled=enable;req[0].amplitude_uA=amplitude;
    if(heartbeat) req[0].last_command_us=time_us_32();
}
void command2(int enable,int amplitude) {
    if (!enable && req[1].enabled) ++req[1].stop_generation;
    req[1].enabled=enable;req[1].amplitude_uA=amplitude;req[1].last_command_us=time_us_32();
}
void dds_shared_init(void) {for(unsigned c=0;c<DDS_CHANNELS;++c)req[c].freq_mHz=DEFAULT_FREQ_MHZ;}
void dds_request_read(unsigned ch,dds_request_t *out){if(!ch)test_request();*out=req[ch];}
void dds_request_write(unsigned ch,const dds_request_t *in){req[ch]=*in;}
void dds_status_read(unsigned ch,dds_status_t *out){*out=stat[ch];}
void dds_status_write(unsigned ch,const dds_status_t *in){stat[ch]=*in;}
void spi_dac_init(void){}
bool spi_dac_iso_fault(unsigned ch){return false;}
void spi_dac_stream_start(void){}
bool spi_dac_stream_service(const uint32_t*i,const uint16_t*const*l,const uint32_t*s){
 for(unsigned c=0;c<DDS_CHANNELS;++c){applied[c]=s[c];applied_inc[c]=i[c];}return true;}
void set_freq(uint32_t mHz){req[0].freq_mHz=mHz;}
uint32_t applied_phase(void){return applied_inc[0];}
bool spi_dac_stream_zero(unsigned ch){return applied[ch]==0;}
uint32_t spi_dac_stream_max_scale(unsigned ch){return applied[ch];}
void app_i2c_slave_init(void){}
void i2c_slave_task(void){}
uint32_t applied_scale(void){return applied[0];}
uint32_t applied_scale2(void){return applied[1];}
/* Electrode-voltage sense: the test sets what the "ADC" sees on each channel. */
static uint16_t sense_mV[DDS_CHANNELS]={1000,1000};
void set_sense(unsigned mV){sense_mV[0]=mV;}
void set_sense2(unsigned mV){sense_mV[1]=mV;}
void vsense_hw_init(void){}
bool vsense_hw_poll(vsense_reading_t *out){
 static unsigned n; if(++n%6)return false; /* one capture per ~5 ms, like the hardware */
 out->peak_mV[0]=sense_mV[0];out->peak_mV[1]=sense_mV[1];return true;
}
unsigned status_vpeak(void){return stat[0].vpeak_mV[0];}
unsigned status_vpeak2(void){return stat[1].vpeak_mV[0];}
/* Pure maths check: a sine of the given ADC amplitude on channel 0, a dead amplifier on channel 1. */
extern double sin(double);
unsigned sense_block(unsigned amplitude_counts,unsigned glitch){
 static uint16_t buf[VSENSE_PAIRS*2];
 for(unsigned i=0;i<VSENSE_PAIRS;++i){
  buf[2*i]=(uint16_t)(1787.0+amplitude_counts*sin(i*6.283185307179586*12.0/VSENSE_PAIRS)+0.5);
  buf[2*i+1]=200;
 }
 if(glitch)buf[2*77]=4095;
 vsense_reading_t r;vsense_block(buf,VSENSE_PAIRS,&r);
 return r.peak_mV[0] | (unsigned)(r.peak_mV[1]==VSENSE_INVALID_MV)<<16;
}
unsigned impedance(unsigned mV,unsigned uA){return vsense_impedance_ohm(mV,uA);}
unsigned output_state(void){return stat[0].state;}
unsigned output_state2(void){return stat[1].state;}
unsigned fault_code(void){return stat[0].fault;}
unsigned fault_code2(void){return stat[1].fault;}
uint32_t amp(uint16_t v){return calc_amp_scale(v);}
uint32_t phase(uint32_t v){return calc_phase_inc(v);}
int check_tables(void){
 for(unsigned w=0;w<WAVE_TYPE_COUNT;++w) {
  uint64_t sum=0;
  for(unsigned i=0;i<LUT_SIZE;++i) {
   uint16_t v=lut_table[w][i];sum+=v;
   if(!v || scale_sample(v,0)!=DAC_MIDPOINT || scale_sample(v,AMP_Q16_ONE)!=v)return 1;
  }
  if(sum!=(uint64_t)DAC_MIDPOINT*LUT_SIZE)return 2;
 }
 return 0;
}
