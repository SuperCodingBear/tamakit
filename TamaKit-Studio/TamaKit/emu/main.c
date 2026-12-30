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
static int iolog=0;      /* environment options read once: getenv on every instruction made runs several times slower */
static bool_t h_logen(log_level_t l){return iolog;}
#include <stdarg.h>
static void h_log(log_level_t l,char*b,...){ if(!iolog) return; char buf[256]; va_list ap; va_start(ap,b); vsnprintf(buf,sizeof buf,b,ap); va_end(ap); if(strstr(buf,"nimplemented")||strstr(buf,"nvalid")) fprintf(stderr,"%s",buf); }
static void h_sleep(timestamp_t ts){ if((int)(ts-now)>0) now=ts; }
static timestamp_t h_ts(void){return now;}
static void h_upd(void){}
static void h_mat(u8_t x,u8_t y,bool_t v){lcd[x][y]=v;}
static void h_icon(u8_t i,bool_t v){}
static FILE *sndf=NULL; static int snd_init=0; static FILE *sndlog(void){ if(!snd_init){ snd_init=1; char*f=getenv("SNDLOG"); if(f) sndf=fopen(f,"w"); } return sndf; }
static FILE *sndpc(void){ static int i=0; static FILE*f=NULL; if(!i){ i=1; char*e=getenv("SNDPCLOG"); if(e) f=fopen(e,"w"); } return f; }
static void h_sndpc(char k,u32_t v){ FILE*o=sndpc(); if(o){ state_t*s=cpu_get_state(); fprintf(o,"%llu %c %u %04X\n",(unsigned long long)now,k,v,*s->pc); } }
static void h_freq(u32_t f){ FILE*o=sndlog(); if(o) fprintf(o,"%llu F %u\n",(unsigned long long)now,f); h_sndpc('F',f); }
static void h_play(bool_t e){ FILE*o=sndlog(); if(o) fprintf(o,"%llu E %d\n",(unsigned long long)now,(int)e); h_sndpc('E',(u32_t)e); }
static int h_handler(void){return 0;}
static hal_t hal={.malloc=h_malloc,.free=h_free,.halt=h_halt,.is_log_enabled=h_logen,.log=h_log,.sleep_until=h_sleep,
 .get_timestamp=h_ts,.update_screen=h_upd,.set_lcd_matrix=h_mat,.set_lcd_icon=h_icon,.set_frequency=h_freq,.play_frequency=h_play,.handler=h_handler};
static int osc_writes=0; static int fast=0;
void harness_osc_write(u4_t v,u13_t pc){ fast=(v&8)?1:0; if(getenv("QUIET")) {osc_writes++; return;} if(osc_writes<20) fprintf(stderr,"  F70 <- %X at PC %04X\n",v,pc); osc_writes++; }
static u12_t prog[8192]; static int romwords=8192; extern u4_t harness_shadow[4096]; extern unsigned long harness_wcount[4096]; extern void harness_poke(u12_t n,u4_t v); extern u4_t harness_peek(u12_t n); static unsigned long long pch[8192];
/* LOADSTATE / SAVESTATE=FILE: the whole machine, as tamalive's pet_io keeps it (research runs start from a saved pet) */
static int state_io(const char *path, int save){
  state_t *st=cpu_get_state(); FILE *f=fopen(path, save?"wb":"rb"); if(!f) return 0; int ok=1; u32_t magic=0x31544550u;
#define IO(p,n) do{ if(ok) ok=(save?fwrite((p),(n),1,f):fread((p),(n),1,f))==1; }while(0)
  IO(&magic,sizeof magic); if(ok && magic!=0x31544550u) ok=0;
  IO(st->pc,sizeof *st->pc); IO(st->x,sizeof *st->x); IO(st->y,sizeof *st->y); IO(st->a,sizeof *st->a); IO(st->b,sizeof *st->b);
  IO(st->np,sizeof *st->np); IO(st->sp,sizeof *st->sp); IO(st->flags,sizeof *st->flags); IO(st->tick_counter,sizeof *st->tick_counter);
  IO(st->clk_timer_2hz_timestamp,4); IO(st->clk_timer_4hz_timestamp,4); IO(st->clk_timer_8hz_timestamp,4); IO(st->clk_timer_16hz_timestamp,4);
  IO(st->clk_timer_32hz_timestamp,4); IO(st->clk_timer_64hz_timestamp,4); IO(st->clk_timer_128hz_timestamp,4); IO(st->clk_timer_256hz_timestamp,4);
  IO(st->prog_timer_timestamp,4); IO(st->prog_timer_enabled,sizeof *st->prog_timer_enabled);
  IO(st->prog_timer_data,sizeof *st->prog_timer_data); IO(st->prog_timer_rld,sizeof *st->prog_timer_rld);
  IO(st->call_depth,sizeof *st->call_depth); IO(st->interrupts,sizeof(interrupt_t)*INT_SLOT_NUM); IO(st->cpu_halted,sizeof *st->cpu_halted);
  IO(st->memory,sizeof(MEM_BUFFER_TYPE)*MEM_BUFFER_SIZE); IO(&now,sizeof now);
#undef IO
  fclose(f); if(ok && !save) cpu_refresh_hw(); return ok;
}
/* LINK=OTHER.bin: two pets wired together by their P20 contacts, as Digital Monsters are for a battle. The wire is held
   high and either pet can pull it low. The other pet runs in a second process with its own SCRIPT2, POKE2, WATCH2,
   LOADSTATE2, SAVESTATE2, PCLOG2 and COV2, and writes its screens to OUT.2 and its messages to OUT.2.err. LINK=open: the
   contacts free (P20 reads high). Without LINK the port stays as it was: not emulated, reads 0.
   Each pet publishes its clock and the times it changes the wire; one that reads the wire at tick t first lets the other
   reach t, and sees what it did before t. The result depends on nothing but the two runs, so it repeats exactly. */
#if (defined(__unix__) || defined(__APPLE__)) && !defined(__EMSCRIPTEN__)
#define LINK_OK 1
#include <sys/mman.h>
#include <sys/wait.h>
#include <sched.h>
#include <unistd.h>
#define LINK_RING 65536
typedef struct { volatile u32_t t[2]; volatile int done[2]; volatile u32_t n[2]; struct { u32_t t; int low; } ev[2][LINK_RING]; } link_t;
static link_t *lk=NULL; static pid_t link_pid=0;
#else
typedef struct { int x; } link_t; static link_t *lk=NULL;
#endif
static int link_on=0, link_me=0; static u4_t p2_latch=0xF, p2_dir=0; static u32_t link_t0=0; static FILE*link_log=NULL;
static u32_t link_now(void){ return *cpu_get_state()->tick_counter-link_t0; }
static void link_drive(void){
#if defined(LINK_OK)
  static int was=0; int low=(p2_dir&4)&&!(p2_latch&1); if(low==was) return; was=low;
  if(link_log) fprintf(link_log,"%u %d %d\n",link_now(),link_me,low);
  if(!lk) return; u32_t k=lk->n[link_me]; lk->ev[link_me][k%LINK_RING].t=link_now(); lk->ev[link_me][k%LINK_RING].low=low; __sync_synchronize(); lk->n[link_me]=k+1;
#endif
}
int harness_p2_write(int dir,u4_t v){ if(!link_on) return 0; if(dir) p2_dir=v; else p2_latch=v; link_drive(); return 1; }
int harness_p2_read(u4_t*v){ if(!link_on) return 0; if(p2_dir&4){ *v=p2_latch; return 1; }
  int low=0;
#if defined(LINK_OK)
  if(lk){ int o=!link_me; u32_t t=link_now(); lk->t[link_me]=t; __sync_synchronize();
    u32_t spin=0; int st;
    while((int)(lk->t[o]-t)<0 && !lk->done[o]){ sched_yield();
      if(!(++spin&0xFFF) && (link_pid>0?waitpid(link_pid,&st,WNOHANG)>0:getppid()==1)) lk->done[o]=1; }      /* the other pet's process is gone */
    __sync_synchronize(); static u32_t k=0; static int cur=0; while(k<lk->n[o] && (int)(lk->ev[o][k%LINK_RING].t-t)<0){ cur=lk->ev[o][k%LINK_RING].low; k++; } low=cur; }
#endif
  *v=(u4_t)(0xE|!low); return 1; }
static void link_start(int*argc,char***argv){
  char*e=getenv("LINK"); if(!e) return; link_on=1;
  if(getenv("LINKLOG")) link_log=fopen(getenv("LINKLOG"),"w");
  if(!strcmp(e,"open")) return;
#if defined(LINK_OK)
  lk=mmap(NULL,sizeof *lk,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0); if(lk==MAP_FAILED){ lk=NULL; return; }
  static char rom[4096], out[4096], err[4200]; snprintf(rom,sizeof rom,"%s",e); snprintf(out,sizeof out,"%s.2",*argc>5?(*argv)[5]:"link");
  link_pid=fork(); if(link_pid) return;
  link_me=1; snprintf(err,sizeof err,"%s.err",out); if(!freopen(err,"w",stderr) || !freopen("/dev/null","w",stdout)) _exit(1);
  const char*names[]={"SCRIPT","POKE","WATCH","LOADSTATE","SAVESTATE","PCLOG","COV","LINKLOG"}; char k2[32];
  for(int i=0;i<8;i++){ snprintf(k2,sizeof k2,"%s2",names[i]); char*v=getenv(k2); if(v) setenv(names[i],v,1); else unsetenv(names[i]); }
  link_log=getenv("LINKLOG")?fopen(getenv("LINKLOG"),"w"):NULL; (*argv)[1]=rom; if(*argc>5) (*argv)[5]=out;
#else
  fprintf(stderr,"LINK needs a Unix build\n"); (void)argc; (void)argv;
#endif
}
static void link_tick(void){
#if defined(LINK_OK)
  if(lk) lk->t[link_me]=link_now();
#endif
}
static void link_end(void){
#if defined(LINK_OK)
  if(lk){ __sync_synchronize(); lk->done[link_me]=1; if(link_pid>0){ int st; waitpid(link_pid,&st,0); } }
#endif
}
int main(int argc,char**argv){
  link_start(&argc,&argv);
  FILE*f=fopen(argv[1],"rb"); unsigned char b[16384]; memset(b,0xFF,sizeof b); size_t n=fread(b,1,16384,f); fclose(f); romwords=(int)(n/2);
  for(int i=0;i<8192;i++) prog[i]=(b[2*i]<<8)|b[2*i+1];
  const unsigned roster_mask = getenv("GUARD_ROSTER") ? strtoul(getenv("GUARD_ROSTER"),NULL,16) & 0xF000u : 0;
  iolog=getenv("IOLOG")?1:0; const int tilelog=getenv("TILELOG")?1:0, guard=getenv("GUARD")?1:0;
  double secs=atof(argv[2]); int press=argc>3?atoi(argv[3]):0;
  tamalib_register_hal(&hal);
  tamalib_init(prog,NULL,1000000);
  tamalib_set_exec_mode(EXEC_MODE_RUN);
  state_t*st=cpu_get_state();
  if(getenv("LOADSTATE") && !state_io(getenv("LOADSTATE"),0)){ fprintf(stderr,"cannot load %s\n",getenv("LOADSTATE")); return 1; }
  if(getenv("LOADSTATE")) for(int i=0;i<0xF00;i++) if(i<0x280 || i>=0xE00) harness_shadow[i]=harness_peek(i);
  unsigned long long busy=0,halt=0,busyfast=0; u32_t t0=*st->tick_counter; u32_t lastpress=t0; int btn=0; link_t0=t0;
  /* Optional binary instruction trace: elapsed ticks, PC and stack pointer.
     Record before execution, including instructions shorter than one timer tick. */
  FILE *trace = getenv("TK_TRACE") ? fopen(getenv("TK_TRACE"),"wb") : NULL;
  double trace_from = getenv("TK_TRACE_FROM") ? atof(getenv("TK_TRACE_FROM"))*32768.0 : 0;
  unsigned long long loops=0; u13_t prevpc=0;
  FILE*fr=argc>5?fopen(argv[5],"w"):NULL; /* Elapsed time must survive the 32-bit clock wrap at 36h 24m 32s. */
  unsigned long long nextshot=0, el=0;
  unsigned char fetched[8192]={0};
  const char *fetch_path=getenv("TK_FETCH");
  /* Optional terminal RAM condition for unattended lifetime runs. */
  const char *stop=getenv("TK_STOP");
  unsigned stop_addr=0, stop_mask=0, stop_value=0;
  if(stop && (sscanf(stop,"%x:%x:%x",&stop_addr,&stop_mask,&stop_value)!=3 ||
              stop_addr>=0x280 || stop_mask>15 || !stop_mask || (stop_value & ~stop_mask))) return 1;
  unsigned long long stop_after=~0ULL;
  /* script: every 3 s press A (left), every 9 s press B (middle), every 27 s press C (right); 0.25 s presses */
  while(el < secs*32768){
    { static int npk=-1; static double kt[4000]; static unsigned ka[4000], kv[4000]; static char kd[4000];
      if(npk<0){ npk=0; char*pk=getenv("POKE"); if(pk){ char*buf=strdup(pk); for(char*tok=strtok(buf,",");tok&&npk<4000;tok=strtok(NULL,",")){ if(sscanf(tok,"%lf:%x=%x",&kt[npk],&ka[npk],&kv[npk])==3) npk++; } free(buf);} }
      /* Revisit the unsorted list only at the next event. Equal deadlines
         and overdue events retain their original SCRIPT/POKE ordering. */
      static double nextpoke=0;
      double tsec=el/32768.0;
      if(tsec>=nextpoke){
        nextpoke=1e100;
        for(int i=0;i<npk;i++) if(!kd[i]){
          if(tsec>=kt[i]){
            harness_poke(ka[i],kv[i]); kd[i]=1;
            if(!getenv("QUIETPOKE")) fprintf(stderr,"poke %03X=%X at %.1fs\n",ka[i],kv[i],tsec);
          } else if(kt[i]<nextpoke) nextpoke=kt[i];
        }
      }
    }
    if(press==3){ /* SCRIPT="sec:btn,..." btn L/M/R, T (tap sensor) or combos like LR (0.3 s presses, or sec:btn:dur); FUZZ="seed:start:meangap" random presses after start */
      static int np=-1; static double pt[20000], pd[20000]; static int pb[20000];
      if(np<0){ np=0; char*sc=getenv("SCRIPT"); if(sc){ char*buf=strdup(sc); for(char*tok=strtok(buf,",");tok&&np<20000;tok=strtok(NULL,",")){ double t,du=0.3; char bs[8]={0}; int k=sscanf(tok,"%lf:%7[LMRT]:%lf",&t,bs,&du); if(k>=2){ int m=0; for(char*c=bs;*c;c++) m|=(*c=='L'?1:*c=='M'?2:*c=='T'?8:4); pt[np]=t; pd[np]=du; pb[np]=m; np++; } } free(buf);} }
      static double nextkey=0;
      static int held=0;
      double tsec=el/32768.0;
      if(tsec>=nextkey){
        held=0; nextkey=1e100;
        for(int i=0;i<np;i++){
          if(tsec<pt[i]){ if(pt[i]<nextkey) nextkey=pt[i]; }
          else if(tsec<pt[i]+pd[i]){
            held|=pb[i];
            if(pt[i]+pd[i]<nextkey) nextkey=pt[i]+pd[i];
          }
        }
      }
      int mask=held;
      { static int fz=-2; static unsigned long long rs; static double fstart, gap, nextp=0, until=0; static int fm=0;
        if(fz==-2){ char*e=getenv("FUZZ"); fz=0; if(e){ unsigned long long sd; if(sscanf(e,"%llu:%lf:%lf",&sd,&fstart,&gap)==3){ fz=1; rs=sd*2654435761ULL+1; nextp=fstart; } } }
        if(fz==1 && tsec>=fstart){
          if(tsec>=nextp){ rs^=rs<<13; rs^=rs>>7; rs^=rs<<17; unsigned r=(unsigned)(rs%1000);
            int combos[]={1,1,1,1,2,2,2,4,4,5,3,6,7}; fm=combos[r%13];
            double hold = (r/13)%10==0 ? 1.0+((r/7)%30)/10.0 : 0.15+((r/3)%4)*0.05; until=tsec+hold;
            rs^=rs<<13; rs^=rs>>7; rs^=rs<<17; nextp=until+0.2+gap*((rs%2000)/1000.0);
            if(getenv("FUZZLOG")) fprintf(stderr,"FUZZ t=%.2f btn=%d hold=%.2f\n",tsec,fm,hold); }
          if(tsec<until) mask|=fm; } }
      /* Once the script has released its final key there are no more pin transitions. */
      if(!mask && nextkey>secs && !getenv("FUZZ")) press=0;
      hw_set_button(BTN_LEFT,(mask&1)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_MIDDLE,(mask&2)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_RIGHT,(mask&4)?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_TAP,((mask&8)&&(el>>1&1))?BTN_STATE_PRESSED:BTN_STATE_RELEASED);   /* T: the tap / sound sensor (K03), e.g. the Tamaotch: rings (about 8 kHz) while held, as a knock does; games look for quick edges, not a level */
    }
    if(press==2){
      double tsec=el/32768.0; int A=((int)(tsec*4)%12)==1, B=((int)(tsec*4)%36)==20, C=((int)(tsec*4)%108)==70;
      hw_set_button(BTN_LEFT,A?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_MIDDLE,B?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
      hw_set_button(BTN_RIGHT,C?BTN_STATE_PRESSED:BTN_STATE_RELEASED);
    }
    if(stop && el>=32768ULL*420 && (harness_shadow[stop_addr]&stop_mask)==stop_value && stop_after==~0ULL){
      fprintf(stderr,"TK_END %llu\n",el);
      stop_after=el+32768ULL*60;
    }
    if(el>=stop_after) break;
    if(fr && el>=nextshot){ if(getenv("RAMSNAP")){ for(int i=0;i<0x300;i++) fprintf(fr,"%X",harness_shadow[i]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("BOTH")){ for(int i=0;i<128;i++) fprintf(fr,"%X",harness_shadow[0x100+i]); fputc(' ',fr); for(int blk=0;blk<2;blk++) for(int c=0;c<0x66;c++) fprintf(fr,"%X",harness_shadow[(blk?0xE80:0xE00)+c]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("RAWBUF")){ for(int i=0;i<128;i++) fprintf(fr,"%X",harness_shadow[0x100+i]); fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } if(getenv("RAWVRAM")){ for(int blk=0;blk<2;blk++) for(int c=0;c<40;c++){ int b=harness_shadow[(blk?0xE80:0xE00)+2*c] | (harness_shadow[(blk?0xE80:0xE00)+2*c+1]<<4); fprintf(fr,"%02X",b);} fputc('\n',fr); nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); continue; } nextshot+=(getenv("SHOTSTEP")?atoi(getenv("SHOTSTEP")):8192); for(int y=0;y<16;y++) for(int x=0;x<32;x++) fputc(lcd[x][y]?'#':'.',fr); { char*fm=getenv("FRAMERAM"); if(fm){ fputc(' ',fr); char b2[256]; strncpy(b2,fm,255); b2[255]=0; for(char*tk=strtok(b2,",");tk;tk=strtok(NULL,",")) fprintf(fr,"%X",harness_shadow[strtol(tk,NULL,16)]); } } fputc('\n',fr); }
    u32_t tk=*st->tick_counter; bool_t h=*st->cpu_halted;
    if(press==1 && *st->tick_counter-lastpress>16384){ lastpress=*st->tick_counter; btn=!btn; hw_set_button(BTN_LEFT, btn?BTN_STATE_PRESSED:BTN_STATE_RELEASED); }
    if(trace && !h && el>=trace_from){
      unsigned char rec[8]={el,el>>8,el>>16,el>>24,*st->pc,*st->pc>>8,*st->sp,*st->flags};
      fwrite(rec,1,8,trace);
    }
    if(fetch_path && !h) fetched[*st->pc]=1;
    cpu_step(); el+=(u32_t)(*st->tick_counter-tk); if(link_on) link_tick();
    u32_t d=*st->tick_counter-tk; u13_t pcb=*st->pc; if(h) halt+=d; else { busy+=d; pch[prevpc]+=d; if(fast) busyfast+=d; }
    { static int pcl=-2; if(pcl==-2){ char*e=getenv("PCLOG"); pcl=e?(int)strtol(e,NULL,16):-1; }
      if(tilelog && *st->pc==0x0000 && prevpc!=0x0000) fprintf(stderr,"TILE %X %X %X\n",harness_shadow[0x02],harness_shadow[0x01],harness_shadow[0x00]);
      if(pcl>=0 && *st->pc==pcl && prevpc!=pcl) fprintf(stderr,"PCLOG t=%.3f A=%X B=%X M5D=%X M5E=%X IDX=%X%X X=%03X Y=%03X RET=%X%X%X RET2=%X%X%X MY=%X%X MX=%X%X H=%X%X F=%X\n",(double)el/32768.0,*st->a,*st->b,harness_shadow[0x5D],harness_shadow[0x5E],harness_shadow[0xA9],harness_shadow[0xA8],*st->x,*st->y,harness_shadow[(*st->sp+2)&0xFF],harness_shadow[(*st->sp+1)&0xFF],harness_shadow[*st->sp],harness_shadow[(*st->sp+5)&0xFF],harness_shadow[(*st->sp+4)&0xFF],harness_shadow[(*st->sp+3)&0xFF],harness_peek(*st->y),harness_peek((*st->y-1)&0xFFF),harness_peek(*st->x),harness_peek((*st->x-1)&0xFFF),harness_peek(0x15),harness_peek(0x14),*st->flags); if(pcl>=0 && *st->pc==pcl && prevpc!=pcl && getenv("PCRAM")){ char b2[256]; strncpy(b2,getenv("PCRAM"),255); b2[255]=0; fprintf(stderr,"PCRAM t=%.3f",(double)el/32768.0); for(char*tk=strtok(b2,",");tk;tk=strtok(NULL,",")) fprintf(stderr," %s=%X",tk,harness_shadow[strtol(tk,NULL,16)]); fputc(10,stderr);} }
    if(guard){ static int g=-1; static unsigned long lastloops=0; static double lasthb=0; u13_t pc=*st->pc; double ts=(double)el/32768.0;
      if(g<0){ g=1; }
      if((prog[pc&0x1FFF]==0xFFF && prevpc!=pc) || (int)pc>=romwords) fprintf(stderr,"TRAP pc=%04X prev=%04X t=%.3f (%s)\n",pc,prevpc,ts,(int)pc>=romwords?"outside the ROM":"executing an empty word");
      if(pc==0x0000 && prevpc!=0x0000){ unsigned p=harness_shadow[0x02], stp=(harness_shadow[0x01]<<4)|harness_shadow[0x00]; unsigned a=0x1000+p*0x100+stp; u12_t w=prog[a&0x1FFF];
        if(w==0xFFF || !((w>>8)==9 || (w>>8)==1)) fprintf(stderr,"BADGFX t=%.3f page=%X step=%02X addr=%04X word=%03X M5D=%X M5E=%X\n",ts,p,stp,a,w,harness_shadow[0x5D],harness_shadow[0x5E]); }
      if((harness_shadow[0x5D]>0xB && !(roster_mask & (1u << harness_shadow[0x5D]))) || harness_shadow[0x5E]>(getenv("GUARD_MAXSTATE")?strtol(getenv("GUARD_MAXSTATE"),NULL,16):0xA)){ static double lb=-10; if(ts-lb>5){ lb=ts; fprintf(stderr,"BADSTATE t=%.3f M5D=%X M5E=%X\n",ts,harness_shadow[0x5D],harness_shadow[0x5E]); } }
      if(ts-lasthb>=60){ lasthb=ts; fprintf(stderr,"HB t=%.0f loops=%lu M5D=%X M5E=%X M50=%X M42=%X M51=%X\n",ts,(unsigned long)(loops-lastloops),harness_shadow[0x5D],harness_shadow[0x5E],harness_shadow[0x50],harness_shadow[0x42],harness_shadow[0x51]); lastloops=loops; } }
    { /* WATCH="37,57,..." (hex): every change of those RAM nibbles, with the pc that made it */
      static int nw=-1; static int wa[64]; static u4_t last[64];
      if(nw<0){ nw=0; char*e=getenv("WATCH"); if(e){ char*buf=strdup(e); for(char*tok=strtok(buf,",");tok&&nw<64;tok=strtok(NULL,",")){ wa[nw]=(int)strtol(tok,NULL,16)&0xFFF; last[nw]=harness_shadow[wa[nw]]; nw++; } free(buf);} }
      for(int i=0;i<nw;i++) if(harness_shadow[wa[i]]!=last[i]){ fprintf(stderr,"WATCH t=%.3f M%03X %X->%X pc=%04X prev=%04X\n",(double)el/32768.0,wa[i],last[i],harness_shadow[wa[i]],*st->pc,prevpc); last[i]=harness_shadow[wa[i]]; } }
    if(*st->pc==0x01A0 && prevpc!=0x01A0) loops++; prevpc=*st->pc;
  }
  printf("emulated %.0fs: CPU busy %.1f%% of the time, halted %.1f%%; main-loop passes %llu (%.1f/s); F70 writes %d; busy time on fast clock %.1f%%\n",
    (double)el/32768.0,100.0*busy/(busy+halt),100.0*halt/(busy+halt),loops,loops/((double)el/32768.0),osc_writes,busy?100.0*busyfast/busy:0);
  if(getenv("WHIST")){ FILE*o=fopen(getenv("WHIST"),"w"); for(int i=0;i<4096;i++) if(harness_wcount[i]) fprintf(o,"%03X %lu\n",i,harness_wcount[i]); fclose(o);} 
  if(getenv("PCHIST")){ FILE*o=fopen(getenv("PCHIST"),"w"); for(int i=0;i<8192;i++) if(pch[i]) fprintf(o,"%04X %llu\n",i,pch[i]); fclose(o);} 
  if(trace) fclose(trace);
  if(fetch_path){
    FILE *o=fopen(fetch_path,"wb");
    if(!o || fwrite(fetched,1,sizeof fetched,o)!=sizeof fetched || fclose(o)) return 1;
  }
  if(getenv("COV")){ extern unsigned char cov_rd[4096][1024], cov_wr[4096][1024], cov_jp[8192][32]; extern unsigned short cov_jpage[8192];
    FILE*o=fopen(getenv("COV"),"w");
    for(int i=0;i<8192;i++) if(pch[i]) fprintf(o,"X %04X %llu\n",i,pch[i]);
    for(int i=0;i<8192;i++) if(cov_jpage[i]) for(int t=0;t<256;t++) if(cov_jp[i][t>>3]&(1<<(t&7))) fprintf(o,"J %04X %04X\n",i,((cov_jpage[i]&0x1F)<<8)|t);
    for(int a=0;a<4096;a++) for(int p=0;p<8192;p++){ if(cov_rd[a][p>>3]&(1<<(p&7))) fprintf(o,"R %03X %04X\n",a,p); if(cov_wr[a][p>>3]&(1<<(p&7))) fprintf(o,"W %03X %04X\n",a,p); }
    fclose(o); }
  if(argc>4){ for(int y=0;y<16;y++){ for(int x=0;x<32;x++) putchar(lcd[x][y]?'#':'.'); putchar('\n'); } }
  if(getenv("SAVESTATE")) state_io(getenv("SAVESTATE"),1);
  if(fr) fclose(fr);
  link_end();
  return 0;
}
