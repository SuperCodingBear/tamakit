/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
/* Reference run for the TamaTool cross-check (tests/test_tamatool.py).
   lib/ is tamalib exactly as TamaTool ships it (submodule commit daff0223, unmodified; GPL-2.0, lib/LICENSE);
   load_rom() is TamaTool's program_load() (src/program.c) without SDL. Input is the three buttons, output is what
   the LCD shows. Optional POKE="sec:ADDR=V,..." (as the kit emulator) sets RAM nibbles at those times, to reach a
   state (such as an evolution) quickly; without it nothing here changes the emulated memory.
   usage: tamaref ROM SECONDS FRAMES_OUT   env SCRIPT="sec:L|M|R[:dur],..." (same format as the test harness),
          SHOTSTEP=ticks between frames (default 8192 = 4 a second) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lib/tamalib.h"
#include "lib/hw.h"
#include "lib/cpu.h"
static timestamp_t now = 0; static bool_t lcd[32][16];
static void *h_malloc(u32_t s) { return malloc(s); } static void h_free(void *p) { free(p); }
static void h_halt(void) { exit(2); } static bool_t h_logen(log_level_t l) { return 0; }
static void h_log(log_level_t l, char *b, ...) {}
static void h_sleep(timestamp_t ts) { if ((int)(ts - now) > 0) now = ts; }
static timestamp_t h_ts(void) { return now; } static void h_upd(void) {}
static void h_mat(u8_t x, u8_t y, bool_t v) { lcd[x][y] = v; } static void h_icon(u8_t i, bool_t v) {}
static void h_freq(u32_t f) {} static void h_play(bool_t e) {} static int h_handler(void) { return 0; }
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

int main(int argc, char **argv) {
  u32_t size; u12_t *prog = load_rom(argv[1], &size); if (!prog) { fprintf(stderr, "cannot read %s\n", argv[1]); return 1; }
  double secs = atof(argv[2]); FILE *fr = fopen(argv[3], "w");
  int np = 0; static double pt[20000], pd[20000]; static int pb[20000];
  char *sc = getenv("SCRIPT");
  if (sc) { char *buf = strdup(sc); for (char *tok = strtok(buf, ","); tok && np < 20000; tok = strtok(NULL, ",")) {
    double t, du = 0.3; char bs[8] = {0}; int k = sscanf(tok, "%lf:%7[LMR]:%lf", &t, bs, &du);
    if (k >= 2) { int m = 0; for (char *c = bs; *c; c++) m |= (*c == 'L' ? 1 : *c == 'M' ? 2 : 4); pt[np] = t; pd[np] = du; pb[np] = m; np++; } } }
  u32_t step = getenv("SHOTSTEP") ? atoi(getenv("SHOTSTEP")) : 8192;
  int nk = 0; static double kt[4000]; static unsigned ka[4000], kv[4000]; static int kd[4000];
  char *pk = getenv("POKE");
  if (pk) { char *buf = strdup(pk); for (char *tok = strtok(buf, ","); tok && nk < 4000; tok = strtok(NULL, ",")) if (sscanf(tok, "%lf:%x=%x", &kt[nk], &ka[nk], &kv[nk]) == 3) nk++; }
  tamalib_register_hal(&hal); tamalib_init(prog, NULL, 1000000); tamalib_set_exec_mode(EXEC_MODE_RUN);
  state_t *st = cpu_get_state(); u32_t t0 = *st->tick_counter, next = t0;
  while ((double)(*st->tick_counter - t0) < secs * 32768) {
    double tsec = (*st->tick_counter - t0) / 32768.0; int mask = 0;
    for (int i = 0; i < np; i++) if (tsec >= pt[i] && tsec < pt[i] + pd[i]) mask |= pb[i];
    for (int i = 0; i < nk; i++) if (!kd[i] && tsec >= kt[i]) { SET_MEMORY(st->memory, ka[i], kv[i]); kd[i] = 1; }
    hw_set_button(BTN_LEFT, (mask & 1) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
    hw_set_button(BTN_MIDDLE, (mask & 2) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
    hw_set_button(BTN_RIGHT, (mask & 4) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
    if (*st->tick_counter >= next) { next += step; for (int y = 0; y < 16; y++) for (int x = 0; x < 32; x++) fputc(lcd[x][y] ? '#' : '.', fr); fputc('\n', fr); }
    cpu_step();
  }
  fclose(fr); return 0;
}
