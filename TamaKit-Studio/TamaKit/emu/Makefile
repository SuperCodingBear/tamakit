# Test-harness build of tamalib (GPL-2.0, see LICENSE): scripted input, RAM/frame/sound capture, guard, fuzz, coverage, tracing.
# tamaref: the pristine tamalib that TamaTool uses (tools/tamatool_ref), for the frame-by-frame cross-check.
OUT ?= ../build/emu
REF = ../tools/tamatool_ref
all: $(OUT)/tamacov $(OUT)/tamaref $(OUT)/tamalive
$(OUT)/tamacov: main.c tamalib.c cpu.c hw.c *.h
	mkdir -p $(OUT)
	gcc -O2 -DCOV -o $@ main.c tamalib.c cpu.c hw.c
$(OUT)/tamaref: $(REF)/ref.c $(REF)/lib/*.c $(REF)/lib/*.h $(REF)/hal_types.h
	mkdir -p $(OUT)
	gcc -O2 -I$(REF) -I$(REF)/lib -o $@ $(REF)/ref.c $(REF)/lib/tamalib.c $(REF)/lib/cpu.c $(REF)/lib/hw.c
$(OUT)/tamalive: $(REF)/live.c $(REF)/lib/*.c $(REF)/lib/*.h $(REF)/hal_types.h
	mkdir -p $(OUT)
	gcc -O2 -I$(REF) -I$(REF)/lib -o $@ $(REF)/live.c $(REF)/lib/tamalib.c $(REF)/lib/cpu.c $(REF)/lib/hw.c
clean:
	rm -f $(OUT)/tamacov $(OUT)/tamaref $(OUT)/tamalive
