/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
/* Live play in the browser (built by tools/make_web.py): TamaTool's own tamalib (tools/tamatool_ref/lib, unmodified, GPL-2.0-or-later) as a
   WebAssembly module the page drives every animation frame.
   live_rom(n) -> a buffer for the ROM's n bytes;  live_init(n) after filling it;  live_buttons(mask: 1 A, 2 B, 4 C);
   live_run(ticks): run that many 32768 Hz ticks;  live_screen() -> 512 bytes (1 = dot on, row by row) + 8 icons;
   live_freq() the buzzer's frequency in dHz, live_buzz() 1 while it sounds; live_sound() / live_sound_n() /
   live_sound_clear() every change since the last clear, timed;  live_ram() -> 0x300 nibbles;
   live_seconds() the pet time.  live_poke(addr, value) one RAM nibble.
   Pets: live_save() -> the whole machine in a buffer of live_state_size() bytes, in the desktop's .tkpet layout
   (tools/tamatool_ref/live.c pet_io: the same fields, same order), so pet files move between the two;
   live_load_buf(n) -> a buffer to fill with a saved state, then live_load(n) puts it back (1 = done). */
#include <stdlib.h>
#include <string.h>
#include "lib/tamalib.h"
#include "lib/hw.h"
#include "lib/cpu.h"
#define EXPORT(n) __attribute__((export_name(#n)))
static timestamp_t now = 0; static unsigned char scr[520], ram[0x300], *rom = NULL;
static u32_t freq = 0; static int buzz = 0; static unsigned long long ticks = 0; static u32_t prevtick = 0;
static void *h_malloc(u32_t s) { return malloc(s); } static void h_free(void *p) { free(p); }
static void h_halt(void) {} static bool_t h_logen(log_level_t l) { return 0; } static void h_log(log_level_t l, char *b, ...) {}
static void h_sleep(timestamp_t ts) { if ((int)(ts - now) > 0) now = ts; } static timestamp_t h_ts(void) { return now; }
static void h_upd(void) {} static void h_mat(u8_t x, u8_t y, bool_t v) { if (x < 32 && y < 16) scr[y * 32 + x] = v ? 1 : 0; }
static void h_icon(u8_t i, bool_t v) { if (i < 8) scr[512 + i] = v ? 1 : 0; }
/* every buzzer change, with when it happened (ticks since the start of this live_run), so the page plays each
   note at its own time instead of only what the buzzer is doing at the end of a frame */
#define SNDMAX 2048
static int snd[SNDMAX * 3], sndn = 0, started = 0; static unsigned long long runstart = 0;
static void snd_push(int kind, int val) {
  long long off = 0;
  if (started) { u32_t t = *cpu_get_state()->tick_counter; off = (long long)(ticks + (u32_t)(t - prevtick)) - (long long)runstart; if (off < 0) off = 0; }
  if (sndn < SNDMAX) { snd[3 * sndn] = (int)off; snd[3 * sndn + 1] = kind; snd[3 * sndn + 2] = val; sndn++; }
}
static void h_freq(u32_t f) { freq = f; snd_push(0, (int)f); } static void h_play(bool_t e) { buzz = e ? 1 : 0; snd_push(1, buzz); }
static int h_handler(void) { return 0; }
static hal_t hal = {.malloc = h_malloc, .free = h_free, .halt = h_halt, .is_log_enabled = h_logen, .log = h_log,
  .sleep_until = h_sleep, .get_timestamp = h_ts, .update_screen = h_upd, .set_lcd_matrix = h_mat, .set_lcd_icon = h_icon,
  .set_frequency = h_freq, .play_frequency = h_play, .handler = h_handler};
static u12_t *prog = NULL;
EXPORT(live_rom) unsigned char *live_rom(int n) { free(rom); rom = malloc(n); return rom; }
EXPORT(live_init) int live_init(int n) {             /* TamaTool's program_load(), from memory */
  free(prog); int words = n / 2; prog = malloc(words * sizeof(u12_t));
  for (int i = 0; i < words; i++) prog[i] = rom[2 * i + 1] | ((rom[2 * i] & 0xF) << 8);
  memset(scr, 0, sizeof scr); now = 0; ticks = 0; freq = 0; buzz = 0; started = 0; sndn = 0; runstart = 0;
  tamalib_register_hal(&hal); if (tamalib_init(prog, NULL, 1000000)) return 0;
  tamalib_set_exec_mode(EXEC_MODE_RUN); prevtick = *cpu_get_state()->tick_counter; started = 1; return 1;
}
EXPORT(live_buttons) void live_buttons(int m) {
  hw_set_button(BTN_LEFT, (m & 1) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
  hw_set_button(BTN_MIDDLE, (m & 2) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
  hw_set_button(BTN_RIGHT, (m & 4) ? BTN_STATE_PRESSED : BTN_STATE_RELEASED);
}
EXPORT(live_run) void live_run(int n) {
  state_t *st = cpu_get_state(); unsigned long long goal = ticks + (unsigned)n; int steps = 0; runstart = ticks;
  while (ticks < goal && steps < 2000000) { cpu_step(); u32_t t = *st->tick_counter; ticks += (u32_t)(t - prevtick); prevtick = t; steps++; }
}
EXPORT(live_screen) unsigned char *live_screen(void) { return scr; }
EXPORT(live_freq) int live_freq(void) { return (int)freq; }
EXPORT(live_buzz) int live_buzz(void) { return buzz; }
EXPORT(live_sound) int *live_sound(void) { return snd; }          /* [offset ticks, 0 = frequency (dHz) / 1 = on-off, value] x n */
EXPORT(live_sound_n) int live_sound_n(void) { return sndn; }
EXPORT(live_sound_clear) void live_sound_clear(void) { sndn = 0; }
EXPORT(live_seconds) double live_seconds(void) { return ticks / 32768.0; }
EXPORT(live_ram) unsigned char *live_ram(void) { state_t *st = cpu_get_state(); for (int a = 0; a < 0x300; a++) ram[a] = GET_MEMORY(st->memory, a) & 0xF; return ram; }

/* the whole machine, as the desktop's pet_io() writes it (tools/tamatool_ref/live.c) */
#define PET_MAGIC 0x31544550u
static unsigned char *pet = NULL; static int petn = 0, peto = 0, petsave = 1, petok = 1;
static void io(void *p, int n) { if (!petok) return; if (petsave) memcpy(pet + peto, p, n); else { if (peto + n > petn) { petok = 0; return; } memcpy(p, pet + peto, n); } peto += n; }
static int pet_walk(void) {
  state_t *st = cpu_get_state(); u32_t magic = PET_MAGIC; peto = 0; petok = 1;
  io(&magic, sizeof magic); if (petok && magic != PET_MAGIC) return 0;
  io(st->pc, sizeof *st->pc); io(st->x, sizeof *st->x); io(st->y, sizeof *st->y); io(st->a, sizeof *st->a); io(st->b, sizeof *st->b);
  io(st->np, sizeof *st->np); io(st->sp, sizeof *st->sp); io(st->flags, sizeof *st->flags);
  io(st->tick_counter, sizeof *st->tick_counter);
  io(st->clk_timer_2hz_timestamp, 4); io(st->clk_timer_4hz_timestamp, 4); io(st->clk_timer_8hz_timestamp, 4); io(st->clk_timer_16hz_timestamp, 4);
  io(st->clk_timer_32hz_timestamp, 4); io(st->clk_timer_64hz_timestamp, 4); io(st->clk_timer_128hz_timestamp, 4); io(st->clk_timer_256hz_timestamp, 4);
  io(st->prog_timer_timestamp, 4); io(st->prog_timer_enabled, sizeof *st->prog_timer_enabled);
  io(st->prog_timer_data, sizeof *st->prog_timer_data); io(st->prog_timer_rld, sizeof *st->prog_timer_rld);
  io(st->call_depth, sizeof *st->call_depth);
  io(st->interrupts, sizeof(interrupt_t) * INT_SLOT_NUM);
  io(st->cpu_halted, sizeof *st->cpu_halted);
  io(st->memory, sizeof(MEM_BUFFER_TYPE) * MEM_BUFFER_SIZE);
  io(&ticks, sizeof ticks);
  return petok;
}
EXPORT(live_state_size) int live_state_size(void) { free(pet); pet = malloc(1 << 16); petsave = 1; petn = 1 << 16; pet_walk(); return peto; }
EXPORT(live_save) unsigned char *live_save(void) { live_state_size(); return pet; }
EXPORT(live_load_buf) unsigned char *live_load_buf(int n) { free(pet); pet = malloc(n); petn = n; return pet; }
EXPORT(live_load) int live_load(int n) {
  petsave = 0; petn = n; int ok = pet_walk() && peto == n;
  if (ok) { cpu_refresh_hw(); prevtick = *cpu_get_state()->tick_counter; }
  return ok;
}
EXPORT(live_poke) void live_poke(int a, int v) { if (a >= 0 && a < 0x300) { state_t *st = cpu_get_state(); SET_MEMORY(st->memory, a, v & 0xF); } }
