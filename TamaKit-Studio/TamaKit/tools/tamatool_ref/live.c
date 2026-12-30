/* Live play for the app (tamakit/gui): TamaTool's own tamalib (tools/tamatool_ref/lib, unmodified, GPL-2.0) run in real
   time, driven over stdin / stdout by the app server.
   usage: tamalive ROM
   stdin, one command a line:  k MASK   the buttons held now (1 = A / left, 2 = B / middle, 4 = C / right)
                               s SPEED  1 = real time, 2, 4, 10 ...; 0 = as fast as it goes
                               p 0|1    pause / run
                               q        quit
   stdout, one event a line:   F <512 # or .> <8 icons 0/1>   the screen (row by row) and the menu icons, when they change
                               S <freq in dHz>   the buzzer's frequency      E 0|1   buzzer off / on
                               R <t> <hex of RAM 0x040-0x05F>   about once a second (character, hunger, ...)
   debug:  w ADDR VALUE   write one RAM nibble (hex address below 0x300, hex value)
   pets:   v FILE   save the whole machine (registers, timers, interrupts, memory, the pet time) to FILE; answers "V ok" or "V fail"
           l FILE   load it back; answers "L ok" or "L fail" (the screen is then redrawn from memory) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
static int input_ready(void) { DWORD n = 0; return PeekNamedPipe(GetStdHandle(STD_INPUT_HANDLE), NULL, 0, NULL, &n, NULL) && n > 0; }
static void nap(void) { Sleep(4); }
#else
#include <poll.h>
#include <unistd.h>
static int input_ready(void) { struct pollfd pf = {.fd = 0, .events = POLLIN}; return poll(&pf, 1, 0) > 0; }
static void nap(void) { usleep(4000); }
#endif
#include "lib/tamalib.h"
#include "lib/hw.h"
#include "lib/cpu.h"
static timestamp_t now = 0; static bool_t lcd[32][16], icons[8];
static void *h_malloc(u32_t s) { return malloc(s); } static void h_free(void *p) { free(p); }
static void h_halt(void) { exit(2); } static bool_t h_logen(log_level_t l) { return 0; }
static void h_log(log_level_t l, char *b, ...) {}
static void h_sleep(timestamp_t ts) { if ((int)(ts - now) > 0) now = ts; }
static timestamp_t h_ts(void) { return now; } static void h_upd(void) {}
static void h_mat(u8_t x, u8_t y, bool_t v) { lcd[x][y] = v; } static void h_icon(u8_t i, bool_t v) { if (i < 8) icons[i] = v; }
static u32_t lastf = 0xFFFFFFFF; static int laste = -1;                       /* the buzzer: changes only */
static void h_freq(u32_t f) { if (f != lastf) { lastf = f; printf("S %u\n", f); fflush(stdout); } }
static void h_play(bool_t e) { if ((int)e != laste) { laste = e; printf("E %d\n", e ? 1 : 0); fflush(stdout); } }
static int h_handler(void) { return 0; }
static hal_t hal = {.malloc = h_malloc, .free = h_free, .halt = h_halt, .is_log_enabled = h_logen, .log = h_log,
  .sleep_until = h_sleep, .get_timestamp = h_ts, .update_screen = h_upd, .set_lcd_matrix = h_mat, .set_lcd_icon = h_icon,
  .set_frequency = h_freq, .play_frequency = h_play, .handler = h_handler};

static u12_t *load_rom(const char *path, u32_t *size) {          /* TamaTool's program_load() */
  FILE *f = fopen(path, "rb"); if (!f) return NULL;
  fseek(f, 0, SEEK_END); *size = ftell(f) / 2; fseek(f, 0, SEEK_SET);
  u12_t *program = malloc(*size * sizeof(u12_t)); unsigned char buf[2];
  for (u32_t i = 0; i < *size; i++) { if (fread(buf, 2, 1, f) != 1) return NULL; program[i] = buf[1] | ((buf[0] & 0xF) << 8); }
  fclose(f); return program;
}
#ifdef _WIN32
static double wall(void) { LARGE_INTEGER f, c; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&c); return (double)c.QuadPart / (double)f.QuadPart; }
#else
static double wall(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#endif

/* the whole machine, as TamaTool's own state save keeps it: every field of state_t, the interrupts and the memory */
#define PET_MAGIC 0x31544550u   /* "PET1" */
static int pet_io(const char *path, int save, unsigned long long *ticks) {
  state_t *st = cpu_get_state(); FILE *f = fopen(path, save ? "wb" : "rb"); if (!f) return 0;
  int ok = 1; u32_t magic = PET_MAGIC;
#define IO(p, n) do { if (ok) ok = (save ? fwrite((p), (n), 1, f) : fread((p), (n), 1, f)) == 1; } while (0)
  IO(&magic, sizeof magic); if (ok && magic != PET_MAGIC) ok = 0;
  IO(st->pc, sizeof *st->pc); IO(st->x, sizeof *st->x); IO(st->y, sizeof *st->y); IO(st->a, sizeof *st->a); IO(st->b, sizeof *st->b);
  IO(st->np, sizeof *st->np); IO(st->sp, sizeof *st->sp); IO(st->flags, sizeof *st->flags);
  IO(st->tick_counter, sizeof *st->tick_counter);
  IO(st->clk_timer_2hz_timestamp, 4); IO(st->clk_timer_4hz_timestamp, 4); IO(st->clk_timer_8hz_timestamp, 4); IO(st->clk_timer_16hz_timestamp, 4);
  IO(st->clk_timer_32hz_timestamp, 4); IO(st->clk_timer_64hz_timestamp, 4); IO(st->clk_timer_128hz_timestamp, 4); IO(st->clk_timer_256hz_timestamp, 4);
  IO(st->prog_timer_timestamp, 4); IO(st->prog_timer_enabled, sizeof *st->prog_timer_enabled);
  IO(st->prog_timer_data, sizeof *st->prog_timer_data); IO(st->prog_timer_rld, sizeof *st->prog_timer_rld);
  IO(st->call_depth, sizeof *st->call_depth);
  IO(st->interrupts, sizeof(interrupt_t) * INT_SLOT_NUM);
  IO(st->cpu_halted, sizeof *st->cpu_halted);
  IO(st->memory, sizeof(MEM_BUFFER_TYPE) * MEM_BUFFER_SIZE);
  IO(ticks, sizeof *ticks);
#undef IO
  fclose(f);
  if (ok && !save) cpu_refresh_hw();
  return ok;
}

int main(int argc, char **argv) {
  if (argc < 2) { fprintf(stderr, "usage: tamalive ROM\n"); return 1; }
  setvbuf(stdin, NULL, _IONBF, 0);            /* unbuffered: every waiting command line is seen by input_ready(), not left in a stdio buffer */
  u32_t size; u12_t *prog = load_rom(argv[1], &size); if (!prog) { fprintf(stderr, "cannot read %s\n", argv[1]); return 1; }
  tamalib_register_hal(&hal); tamalib_init(prog, NULL, 1000000); tamalib_set_exec_mode(EXEC_MODE_RUN);
  state_t *st = cpu_get_state();
  double speed = 1, w0 = wall(), lastframe = 0, lastram = 0; unsigned long long ticks = 0; u32_t prevtick = *st->tick_counter;
  /* Optional arcade entry. Emulate holding A across reset, then release. */
  int boot_a = argc == 3 && !strcmp(argv[2], "--boot-a");
  if (boot_a) hw_set_button(BTN_LEFT, BTN_STATE_PRESSED);
  double base_ticks = 0; int paused = 0; char last[600] = "", line[1100];
  for (;;) {
    while (input_ready()) {                                                 /* commands */
      if (!fgets(line, sizeof line, stdin)) return 0;
      int v; double d;
      if (line[0] == 'q') return 0;
      if (line[0] == 'k' && sscanf(line + 1, "%d", &v) == 1) {
        hw_set_button(BTN_LEFT, (v & 1) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
        hw_set_button(BTN_MIDDLE, (v & 2) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
        hw_set_button(BTN_RIGHT, (v & 4) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
      }
      unsigned wa, wv;                                                     /* w ADDR VALUE: write one RAM nibble (hex) */
      if (line[0] == 'w' && sscanf(line + 1, "%x %x", &wa, &wv) == 2 && wa < 0x300) SET_MEMORY(st->memory, wa, wv & 0xF);
      if (line[0] == 'v' || line[0] == 'l') {                                /* v / l FILE: save / load the machine */
        char *path = line + 1; while (*path == ' ') path++; path[strcspn(path, "\r\n")] = 0;
        int ok = pet_io(path, line[0] == 'v', &ticks);
        if (ok && line[0] == 'l') { prevtick = *st->tick_counter; base_ticks = (double)ticks; w0 = wall(); last[0] = 0; }
        printf("%c %s\n", line[0] == 'v' ? 'V' : 'L', ok ? "ok" : "fail"); fflush(stdout);
      }
      if ((line[0] == 's' && sscanf(line + 1, "%lf", &d) == 1) || line[0] == 'p') {   /* new pace from here */
        if (line[0] == 'p') paused = atoi(line + 1); else speed = d;
        base_ticks = (double)ticks; w0 = wall();
      }
    }
    double el = wall() - w0;
    double target = paused ? (double)ticks : (speed > 0 ? base_ticks + el * speed * 32768 : (double)ticks + 32768 * 0.05);
    int n = 0;
    while ((double)ticks < target && n < 400000) {                          /* run up to now */
      if (boot_a && ticks >= 16384) {
        hw_set_button(BTN_LEFT, BTN_STATE_RELEASED);
        boot_a = 0;
      }
      cpu_step(); u32_t t = *st->tick_counter; ticks += (u32_t)(t - prevtick); prevtick = t; n++;
    }
    double w = wall();
    if (w - lastframe >= 1.0 / 30) {                                        /* the screen, when it changed */
      lastframe = w; char cur[600]; int k = 0;
      for (int y = 0; y < 16; y++) for (int x = 0; x < 32; x++) cur[k++] = lcd[x][y] ? '#' : '.';
      cur[k++] = ' '; for (int i = 0; i < 8; i++) cur[k++] = icons[i] ? '1' : '0'; cur[k] = 0;
      if (strcmp(cur, last)) { strcpy(last, cur); printf("F %s\n", cur); fflush(stdout); }
    }
    if (w - lastram >= 1.0) {
      lastram = w; printf("R %.1f ", ticks / 32768.0);
      for (int a = 0; a < 0x300; a++) printf("%X", GET_MEMORY(st->memory, a) & 0xF);     /* all of RAM: the pet (0x40-0x5F) and the rules' variables */
      printf("\n"); fflush(stdout);
    }
    if (paused || (speed > 0 && (double)ticks >= target)) nap();
  }
}
