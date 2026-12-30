"""Build a dedicated no-logging CPU runner for Nursery's button scripts."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path


def build(output):
    source = Path(__file__).resolve().parents[1] / "emu"
    cpu = (source / "cpu.c").read_text()
    main = (source / "main.c").read_text()
    # Keep the original CPU instructions, timestamps, cycles and device handling.
    # Use direct calls for opcode callbacks so the compiler can inline them.
    ops = re.findall(r"&(op_\w+)\s*}", cpu.split("static const op_t ops[] = {")[1].split("{NULL")[0])
    assert len(ops) == 108
    dispatch = "switch(i){\n"
    for i, op in enumerate(ops):
        dispatch += f"case {i}: {op}((op & (ops[{i}].mask_arg0 ? ops[{i}].mask_arg0 : ~ops[{i}].mask)) >> ops[{i}].shift_arg0, ops[{i}].mask_arg0 ? op & ~(ops[{i}].mask|ops[{i}].mask_arg0) : 0);break;\n"
    start = cpu.index("/* Process the OP code */")
    cpu = (
        cpu[:start]
        + dispatch
        + "}\n"
        + cpu[cpu.index("/* Prepare for the next instruction */", start) :]
    )
    cpu = cpu.replace("print_state(i, op, pc);", "").replace(
        "ticks_pending = scaled_cycle_accumulator/cpu_frequency;",
        """ticks_pending = cpu_frequency==TICK_FREQUENCY ? scaled_cycle_accumulator/TICK_FREQUENCY : scaled_cycle_accumulator/OSC3_FREQUENCY;""",
    )
    # Check divided clock timers only at their common fastest boundary.
    cpu = cpu.replace(
        "handle_timers();",
        """if(tick_counter-clk_timer_256hz_timestamp >= TIMER_256HZ_PERIOD ||
         (prog_timer_enabled && tick_counter-prog_timer_timestamp>=TIMER_256HZ_PERIOD))handle_timers();""",
    )
    # No link, profiling or debugger. Avoid repeated pin writes after release.
    main = (
        main[: main.index("    u32_t d=*st->tick_counter-tk;")]
        + "  }\n"
        + main[main.index('  if(getenv("SAVESTATE"))') :]
    )
    main = main.replace(
        "  link_start(&argc,&argv);",
        """  if(argc!=6 || !getenv("QUIET") || !getenv("RAMSNAP") || getenv("LINK") || getenv("POKE") || getenv("FUZZ") || getenv("TK_FETCH") || getenv("COV") || getenv("TK_STOP"))return 2;""",
    )
    cpu = re.sub(r"g_hal->log\([^;\n]+\);", "(void)0;", cpu).replace("if (cov_enabled())", "if (0)")
    # Fold only whole five-cycle HALT steps. The first timer boundary, host
    # sample and pending interrupt all stop aggregation. No keys during batching.
    cpu = cpu.replace("timestamp_t since, u8_t cycles", "timestamp_t since, u32_t cycles")
    cpu = cpu.replace("int cpu_step(void)", "static u32_t runway;\nint cpu_step(void)")
    cpu = cpu.replace(
        "ref_ts = wait_for_cycles(ref_ts, 5);",
        """
        unsigned count=1;
        if(runway>1){
            unsigned until=TIMER_256HZ_PERIOD-(tick_counter-clk_timer_256hz_timestamp);
            if(prog_timer_enabled){
                unsigned limit=TIMER_256HZ_PERIOD-(tick_counter-prog_timer_timestamp);
                if(limit<until)until=limit;
            }
            if(runway<until)until=runway;
            if(until && until<=128){
                count=(until*cpu_frequency-scaled_cycle_accumulator+5*TICK_FREQUENCY-1)/(5*TICK_FREQUENCY);
                for(unsigned slot=0;slot<INT_SLOT_NUM;slot++)if(interrupts[slot].triggered)count=1;
            }
        }
        ref_ts=wait_for_cycles(ref_ts,5*count);""",
    )
    cpu += """
    unsigned run_quiet(unsigned ticks){
        unsigned start=tick_counter;
        while(tick_counter-start<ticks){
            runway=ticks-(tick_counter-start);
            if(cpu_step())exit(3);
        }
        runway=0;return tick_counter-start;
    }
    """
    main = main.replace(
        "    u32_t tk=*st->tick_counter;",
        """
    if(!press && el<nextshot){
        extern unsigned run_quiet(unsigned);
        unsigned limit=secs*32768-el;
        if(nextshot-el < limit)limit=nextshot-el;
        if(limit){el+=run_quiet(limit);continue;}
    }
    u32_t tk=*st->tick_counter;""",
    )
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "cpu.c").write_text(cpu)
        (d / "main.c").write_text(main)
        subprocess.run(
            [
                "gcc",
                "-DCOV",
                "-DOP_LOOKUP_TABLE=1",
                "-O3",
                "-flto",
                "-I",
                str(source),
                str(d / "main.c"),
                str(d / "cpu.c"),
                str(source / "hw.c"),
                str(source / "tamalib.c"),
                "-o",
                str(output),
            ],
            check=True,
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
