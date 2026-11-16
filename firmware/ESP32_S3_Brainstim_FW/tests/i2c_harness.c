#include "dds_state.h"
#include "i2c_slave.h"
#include "pico/i2c_slave.h"
/* Two slaves on one bus: i2c1 is channel 0, i2c0 is channel 1. `port` picks which one the
 * test is talking to. */
static dds_request_t r[DDS_CHANNELS];
static dds_status_t s[DDS_CHANNELS];
static i2c_slave_handler_t handler;
static uint8_t incoming,outgoing,addr[DDS_CHANNELS];
static unsigned port;
static i2c_inst_t *bus(void){return port?i2c0:i2c1;}
uint32_t test_now(void){return 12345;}
void test_wait(void){}
void test_gpio(unsigned p,unsigned v){}
void dds_request_read(unsigned ch,dds_request_t *out){*out=r[ch];}
void dds_request_write(unsigned ch,const dds_request_t *in){r[ch]=*in;}
void dds_status_read(unsigned ch,dds_status_t *out){*out=s[ch];}
uint8_t i2c_read_byte_raw(i2c_inst_t*p){return incoming;}
void i2c_write_byte_raw(i2c_inst_t*p,uint8_t v){outgoing=v;}
void i2c_slave_init(i2c_inst_t*p,uint8_t a,i2c_slave_handler_t h){handler=h;addr[p==i2c1?0:1]=a;}
void init(void){
 for(unsigned c=0;c<DDS_CHANNELS;++c)r[c].freq_mHz=DEFAULT_FREQ_MHZ;
 s[0].freq_mHz=30000000;s[0].amplitude_uA=5000;s[0].current_uA=1234;s[0].state=OUTPUT_RAMP_DOWN;s[0].switches=SWITCH_OUT;s[0].vpeak_mV[0]=12345;s[0].vpeak_mV[1]=0xFFFF;
 s[1].freq_mHz=2000000;s[1].amplitude_uA=1000;s[1].vpeak_mV[0]=777;s[1].vpeak_mV[1]=12345;
 app_i2c_slave_init();}
void select(unsigned p){port=p;}
unsigned address(unsigned c){return addr[c];}
void receive(unsigned v){incoming=v;handler(bus(),I2C_SLAVE_RECEIVE);}
void finish(void){handler(bus(),I2C_SLAVE_FINISH);}
unsigned request(void){handler(bus(),I2C_SLAVE_REQUEST);return outgoing;}
unsigned freq(void){return r[port].freq_mHz;}
unsigned amp(void){return r[port].amplitude_uA;}
unsigned wave(void){return r[port].waveform;}
unsigned enabled(void){return r[port].enabled;}
unsigned timestamp(void){return r[port].last_command_us;}
