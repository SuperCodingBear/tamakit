#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "tamalib.h"
#include "hw.h"
#include "cpu.h"
static timestamp_t now=0;
static bool_t lcd[32][16];
static void *h_malloc(u32_t s){return malloc(s);} static void h_free(void*p){free(p);}
static void h_halt(void){exit(2);}
static bool_t h_logen(log_level_t l){return getenv("IOLOG")?1:0;}
#include <stdarg.h>
static void h_log(log_level_t l,char*b,...){ if(!getenv("IOLOG")) return; char buf[256]; va_list ap; va_start(ap,b); vsnprintf(buf,sizeof buf,b,ap); va_end(ap); if(strstr(buf,"nimplemented")||strstr(buf,"nvalid")) fprintf(stderr,"%s",buf); }
static void h_sleep(timestamp_t ts){ if((int)(ts-now)>0) now=ts; }
static timestamp_t h_ts(void){return now;}
static void h_upd(void){}
static void h_mat(u8_t x,u8_t y,bool_t v){lcd[x][y]=v;}
static void h_icon(u8_t i,bool_t v){}
static FILE *sndf=NULL; static int snd_init=0; static FILE *sndlog(void){ if(!snd_init){ snd_init=1; char*f=getenv("SNDLOG"); if(f) sndf=fopen(f,"w"); } return sndf; }
static void h_freq(u32_t f){ FILE*o=sndlog(); if(o) fprintf(o,"%llu F %u\n",(unsigned long long)now,f); }
static void h_play(bool_t e){ FILE*o=sndlog(); if(o) fprintf(o,"%llu E %d\n",(unsigned long long)now,(int)e); }
static int h_handler(void){return 0;}
static hal_t hal={.malloc=h_malloc,.free=h_free,.halt=h_halt,.is_log_enabled=h_logen,.log=h_log,.sleep_until=h_sleep,
 .get_timestamp=h_ts,.update_screen=h_upd,.set_lcd_matrix=h_mat,.set_lcd_icon=h_icon,.set_frequency=h_freq,.play_frequency=h_play,.handler=h_handler};
static int osc_writes=0; static int fast=0;
void harness_osc_write(u4_t v,u13_t pc){ fast=(v&8)?1:0; if(getenv("QUIET")) {osc_writes++; return;} if(osc_writes<20) fprintf(stderr,"  F70 <- %X at PC %04X\n",v,pc); osc_writes++; }
static u12_t prog[8192]; static int romwords=8192; extern u4_t harness_shadow[4096]; extern unsigned long harness_wcount[4096]; extern void harness_poke(u12_t n,u4_t v); extern u4_t harness_peek(u12_t n); static unsigned long long pch[8192];
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); unsigned char b[16384]; memset(b,0xFF,sizeof b); size_t n=fread(b,1,16384,f); fclose(f); romwords=(int)(n/2);
  for(int i=0;i<8192;i++) prog[i]=(b[2*i]<<8)|b[2*i+1];
  double secs=atof(argv[2]); int press=argc>3?atoi(argv[3]):0;
  tamalib_register_hal(&hal);
  tamalib_init(prog,NULL,1000000);
  tamalib_set_exec_mode(EXEC_MODE_RUN);
  state_t*st=cpu_get_state();
  unsigned long long busy=0,halt=0,busyfast=0; u32_t t0=*st->tick_counter; u32_t lastpress=t0; int btn=0;
  unsigned long long loops=0; u13_t prevpc=0;
  FILE*fr=argc>5?fopen(argv[5],"w"):NULL; u32_t nextshot=t0;
  /* script: every 3 s press A (left), every 9 s press B (middle), every 27 s press C (right); 0.25 s presses */
  while((double)(*st->tick_counter-t0) < secs*32768){
    u32_t el=*st->tick_counter-t0;
    { static int npk=-1; static double kt[4000]; static unsigned ka[4000], kv[4000]; static char kd[4000];
      if(npk<0){ npk=0; char*pk=getenv("POKE"); if(pk){ char*buf=strdup(pk); for(char*tok=strtok(buf,",");tok&&npk<4000;tok=strtok(NULL,",")){ if(sscanf(tok,"%lf:%x=%x",&kt[npk],&ka[npk],&kv[npk])==3) npk++; } free(buf);} }
      double tsec=el/32768.0; for(int i=0;i<npk;i++) if(!kd[i] && tsec>=kt[i]){ harness_poke(ka[i],kv[i]); kd[i]=1; if(!getenv("QUIETPOKE")) fprintf(stderr,"poke %03X=%X at %.1fs\n",ka[i],kv[i],tsec);} }
    if(press==3){ /* SCRIPT="sec:btn,..." btn L/M/R or combos like LR (0.3 s presses, or sec:btn:dur); FUZZ="seed:start:meangap" random presses after start */
      static int np=-1; static double pt[20000], pd[20000]; static int pb[20000];
      if(np<0){ np=0; char*sc=getenv("SCRIPT"); if(sc){ char*buf=strdup(sc); for(char*tok=strtok(buf,",");tok&&np<20000;tok=strtok(NULL,",")){ double t,du=0.3; char bs[8]={0}; int k=sscanf(tok,"%lf:%7[LMR]:%lf",&t,bs,&du); if(k>=2){ int m=0; for(char*c=bs;*c;c++) m|=(*c=='L'?1:*c=='M'?2:4); pt[np]=t; pd[np]=du; pb[np]=m; np++; } } free(buf);} }
      double tsec=el/32768.0; int mask=0;
      for(int i=0;i<np;i++) if(tsec>=pt[i] && tsec<pt[i]+pd[i]) mask|=pb[i];
      { static int fz=-2; static unsigned long long rs; static double fstart, gap, nextp=0, until=0; static int fm=0;
        if(fz==-2){ char*e=getenv("FUZZ"); fz=0; if(e){ unsigned long long sd; if(sscanf(e,"%llu:%lf:%lf",&sd,&fstart,&gap)==3){ fz=1; rs=sd*2654435761ULL+1; nextp=fstart; } } }
        if(fz==1 && tsec>=fstart){
          if(tsec>=nextp){ rs^=rs<<13; rs^=rs>>7; rs^=rs<<17; unsigned r=(unsigned)(rs%1000);
            int combos[]={1,1,1,1,2,2,2,4,4,5,3,6,7}; fm=combos[r%13];
            double hold = (r/13)%10==0 ? 1.0+((r/7)%30)/10.0 : 0.15+((r/3)%4)*0.05; until=tsec+hold;
            rs^=rs<<13; rs^=rs>>7; rs^=rs<<17; nextp=until+0.2+gap*((rs%2000)/1000.0);
            if(getenv("FUZZLOG")) fprintf(stderr,"FUZZ t=%.2f btn=%d hold=%.2f\n",tsec,fm,hold); }
          if(tsec<until) mask|=fm; } }
      hw_set_button(BTN_LEFT,(mask&1)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_MIDDLE,(mask&2)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_RIGHT,(mask&4)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
    }
    if(press==2){
      double tsec=el/32768.0; int A=((int)(tsec*4)%12)==1, B=((int)(tsec*4)%36)==20, C=((int)(tsec*4)%108)==70;
      hw_set_button(BTN_LEFT,A?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_MIDDLE,B?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_RIGHT,C?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
    }
    if(fr && *st->tick_counter>=nextshot){ if(getenv("RAMSNAP")){ for(int i=0;i<0x300;i++) fprintf(fr,"%X",harness_shadow[i]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("BOTH")){ for(int i=0;i<128;i++) fprintf(fr,"%X",harness_shadow[0x100+i]); fputc(' ',fr); for(int blk=0;blk<2;blk++) for(int c=0;c<0x66;c++) fprintf(fr,"%X",harness_shadow[(blk?0xE80:0xE00)+c]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("RAWBUF")){ for(int i=0;i<128;i++) fprintf(fr,"%X",harness_shadow[0x100+i]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("RAWVRAM")){ for(int blk=0;blk<2;blk++) for(int c=0;c<40;c++){ int b=harness_shadow[(blk?0xE80:0xE00)+2*c] | (harness_shadow[(blk?0xE80:0xE00)+2*c+1]<<4); fprintf(fr,"%02X",b);} fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); for(int y=0;y<16;y++) for(int x=0;x<32;x++) fputc(lcd[x][y]?'#':'.',fr); { char*fm=getenv("FRAMERAM"); if(fm){ fputc(' ',fr); char b2[256]; strncpy(b2,fm,255); b2[255]=0; for(char*tk=strtok(b2,",");tk;tk=strtok(NULL,",")) fprintf(fr,"%X",harness_shadow[strtol(tk,NULL,16)]); } } fputc('\n',fr); }
    u32_t tk=*st->tick_counter; bool_t h=*st->cpu_halted;
    if(press==1 && *st->tick_counter-lastpress>16384){ lastpress=*st->tick_counter; btn=!btn; hw_set_button(BTN_LEFT, btn?BTN_STATE_PRESSED:BTN_STATE_RELEASED); }
    cpu_step();
    u32_t d=*st->tick_counter-tk; u13_t pcb=*st->pc; if(h) halt+=d; else { busy+=d; pch[prevpc]+=d; if(fast) busyfast+=d; }
    { static int pcl=-2; if(pcl==-2){ char*e=getenv("PCLOG"); pcl=e?(int)strtol(e,NULL,16):-1; }
      if(getenv("TILELOG") && *st->pc==0x0000 && prevpc!=0x0000) fprintf(stderr,"TILE %X %X %X\n",harness_shadow[0x02],harness_shadow[0x01],harness_shadow[0x00]);
      if(pcl>=0 && *st->pc==pcl && prevpc!=pcl) fprintf(stderr,"PCLOG t=%.3f A=%X B=%X M5D=%X M5E=%X IDX=%X%X X=%03X Y=%03X RET=%X%X%X RET2=%X%X%X MY=%X%X MX=%X%X H=%X%X\n",(double)(*st->tick_counter-t0)/32768.0,*st->a,*st->b,harness_shadow[0x5D],harness_shadow[0x5E],harness_shadow[0xA9],harness_shadow[0xA8],*st->x,*st->y,harness_shadow[(*st->sp+2)&0xFF],harness_shadow[(*st->sp+1)&0xFF],harness_shadow[*st->sp],harness_shadow[(*st->sp+5)&0xFF],harness_shadow[(*st->sp+4)&0xFF],harness_shadow[(*st->sp+3)&0xFF],harness_peek(*st->y),harness_peek((*st->y-1)&0xFFF),harness_peek(*st->x),harness_peek((*st->x-1)&0xFFF),harness_peek(0x15),harness_peek(0x14)); if(pcl>=0 && *st->pc==pcl && prevpc!=pcl && getenv("PCRAM")){ char b2[256]; strncpy(b2,getenv("PCRAM"),255); b2[255]=0; fprintf(stderr,"PCRAM t=%.3f",(double)(*st->tick_counter-t0)/32768.0); for(char*tk=strtok(b2,",");tk;tk=strtok(NULL,",")) fprintf(stderr," %s=%X",tk,harness_shadow[strtol(tk,NULL,16)]); fputc(10,stderr);} }
    if(getenv("GUARD")){ static int g=-1; static unsigned long lastloops=0; static double lasthb=0; u13_t pc=*st->pc; double ts=(double)(*st->tick_counter-t0)/32768.0;
      if(g<0){ g=1; }
      if((prog[pc&0x1FFF]==0xFFF && prevpc!=pc) || (int)pc>=romwords) fprintf(stderr,"TRAP pc=%04X prev=%04X t=%.3f (%s)\n",pc,prevpc,ts,(int)pc>=romwords?"outside the ROM":"executing an empty word");
      if(pc==0x0000 && prevpc!=0x0000){ unsigned p=harness_shadow[0x02], stp=(harness_shadow[0x01]<<4)|harness_shadow[0x00]; unsigned a=0x1000+p*0x100+stp; u12_t w=prog[a&0x1FFF];
        if(w==0xFFF || !((w>>8)==9 || (w>>8)==1)) fprintf(stderr,"BADGFX t=%.3f page=%X step=%02X addr=%04X word=%03X M5D=%X M5E=%X\n",ts,p,stp,a,w,harness_shadow[0x5D],harness_shadow[0x5E]); }
      if(harness_shadow[0x5D]>0xB || harness_shadow[0x5E]>(getenv("GUARD_MAXSTATE")?strtol(getenv("GUARD_MAXSTATE"),NULL,16):0xA)){ static double lb=-10; if(ts-lb>5){ lb=ts; fprintf(stderr,"BADSTATE t=%.3f M5D=%X M5E=%X\n",ts,harness_shadow[0x5D],harness_shadow[0x5E]); } }
      if(ts-lasthb>=60){ lasthb=ts; fprintf(stderr,"HB t=%.0f loops=%lu M5D=%X M5E=%X M50=%X M42=%X M51=%X\n",ts,(unsigned long)(loops-lastloops),harness_shadow[0x5D],harness_shadow[0x5E],harness_shadow[0x50],harness_shadow[0x42],harness_shadow[0x51]); lastloops=loops; } }
    { static int wa=-2; static u4_t last=0xFF; if(wa==-2){ char*e=getenv("WATCH"); wa=e?(int)strtol(e,NULL,16):-1; if(wa>=0) last=harness_shadow[wa]; }
      if(wa>=0 && harness_shadow[wa]!=last){ fprintf(stderr,"WATCH t=%.3f M%03X %X->%X pc=%04X prev=%04X\n",(double)(*st->tick_counter-t0)/32768.0,wa,last,harness_shadow[wa],*st->pc,prevpc); last=harness_shadow[wa]; } }
    if(*st->pc==0x01A0 && prevpc!=0x01A0) loops++; prevpc=*st->pc;
  }
  printf("emulated %.0fs: CPU busy %.1f%% of the time, halted %.1f%%; main-loop passes %llu (%.1f/s); F70 writes %d; busy time on fast clock %.1f%%\n",
    secs,100.0*busy/(busy+halt),100.0*halt/(busy+halt),loops,loops/secs,osc_writes,busy?100.0*busyfast/busy:0);
  if(getenv("WHIST")){ FILE*o=fopen(getenv("WHIST"),"w"); for(int i=0;i<4096;i++) if(harness_wcount[i]) fprintf(o,"%03X %lu\n",i,harness_wcount[i]); fclose(o);} 
  if(getenv("PCHIST")){ FILE*o=fopen(getenv("PCHIST"),"w"); for(int i=0;i<8192;i++) if(pch[i]) fprintf(o,"%04X %llu\n",i,pch[i]); fclose(o);} 
  if(getenv("COV")){ extern unsigned char cov_rd[4096][1024], cov_wr[4096][1024], cov_jp[8192][32]; extern unsigned short cov_jpage[8192];
    FILE*o=fopen(getenv("COV"),"w");
    for(int i=0;i<8192;i++) if(pch[i]) fprintf(o,"X %04X %llu\n",i,pch[i]);
    for(int i=0;i<8192;i++) if(cov_jpage[i]) for(int t=0;t<256;t++) if(cov_jp[i][t>>3]&(1<<(t&7))) fprintf(o,"J %04X %04X\n",i,((cov_jpage[i]&0x1F)<<8)|t);
    for(int a=0;a<4096;a++) for(int p=0;p<8192;p++){ if(cov_rd[a][p>>3]&(1<<(p&7))) fprintf(o,"R %03X %04X\n",a,p); if(cov_wr[a][p>>3]&(1<<(p&7))) fprintf(o,"W %03X %04X\n",a,p); }
    fclose(o); }
  if(argc>4){ for(int y=0;y<16;y++){ for(int x=0;x<32;x++) putchar(lcd[x][y]?'#':'.'); putchar('\n'); } }
  return 0;
}
