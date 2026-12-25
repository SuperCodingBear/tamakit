# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Ledger: who owns every ROM word and RAM nibble of a build.

ROM word states
  stock   the base ROM's word, untouched
  free    unused: NOP7 filler of the base, the area above the base (16 KB builds), or words a module released
  owned   written by a module (patch, placed code or data); `owner[a]` names the module
  held    reserved by one module for another (`owner[a]` = the module allowed to fill it); not free for anyone else

A module may write a stock word (a patch or hook), a free word, or a word it owns already. Writing a word another
module owns is a conflict. Released words become free and are filled with NOP7 (0xFFF).
"""
EMPTY = 0xFFF


class Conflict(Exception):
    pass


class Ledger:
    def __init__(self, size, base_len, free_runs):
        self.size = size
        self.state = ['stock'] * size
        self.owner = [None] * size
        self.why = [''] * size
        self.kind = [None] * size  # for owned words: 'code', 'data' or 'mixed' (not known word by word)
        for lo, hi in free_runs:
            for a in range(lo, hi + 1): self.state[a] = 'free'
        for a in range(base_len, size): self.state[a] = 'free'
        self.released = {}        # address -> module that released it
        self.ram = {}             # nibble -> (module, why)
        self.amended = {}         # address -> [(previous owner, module that changed it)]

    def claim(self, a, module, why, may_amend=(), kind=None):
        if not 0 <= a < self.size: raise Conflict(f'{module}: address 0x{a:04X} is outside the {self.size}-word ROM')
        st, ow = self.state[a], self.owner[a]
        if st == 'owned' and ow != module and ow not in may_amend:
            raise Conflict(f'{module}: word 0x{a:04X} already belongs to {ow} ({self.why[a]}); wanted for {why}')
        if st == 'held' and ow != module:
            raise Conflict(f'{module}: word 0x{a:04X} is held for {ow} ({self.why[a]}); wanted for {why}')
        if st == 'owned' and ow != module: self.amended.setdefault(a, []).append((ow, module))
        self.state[a] = 'owned'; self.owner[a] = module; self.why[a] = why; self.kind[a] = kind

    def hold(self, a, holder, for_module, why):
        if self.state[a] != 'free': raise Conflict(f'{holder}: cannot hold 0x{a:04X} for {for_module}: it is {self.state[a]} ({self.owner[a]})')
        self.state[a] = 'held'; self.owner[a] = for_module; self.why[a] = f'held by {holder}: {why}'

    def unhold_all(self):
        n = 0
        for a in range(self.size):
            if self.state[a] == 'held': self.state[a] = 'free'; self.owner[a] = None; self.why[a] = ''; n += 1
        return n

    def release(self, a, module, why, moved=False):
        """moved: the words' current content was copied elsewhere by `module` first, so it may release words that
        earlier modules wrote (their edits move with the table)"""
        if self.state[a] == 'owned' and self.owner[a] != module and not moved:
            raise Conflict(f'{module}: cannot release 0x{a:04X}, it belongs to {self.owner[a]}')
        if self.state[a] == 'free': return
        self.state[a] = 'free'; self.owner[a] = None; self.why[a] = ''; self.released[a] = module

    def free_runs(self, lo=0, hi=None, split_pages=True):
        """inclusive (start, end) runs of free words between lo and hi, split at page boundaries if asked"""
        hi = self.size - 1 if hi is None else hi
        runs = []; start = None
        for a in range(lo, hi + 2):
            free = a <= hi and self.state[a] == 'free' and not (split_pages and start is not None and a & 0xFF == 0)
            if free and start is None: start = a
            elif not free and start is not None:
                runs.append((start, a - 1)); start = None
                if a <= hi and self.state[a] == 'free': start = a          # page split: next run starts here
        return runs

    def claim_ram(self, nib, module, why, shared=False):
        if nib in self.ram and self.ram[nib][0] != module and not shared:
            raise Conflict(f'{module}: RAM nibble 0x{nib:03X} already used by {self.ram[nib][0]} ({self.ram[nib][1]})')
        self.ram.setdefault(nib, (module, why))

    def summary(self):
        s = {}
        for a in range(self.size):
            k = self.owner[a] if self.state[a] == 'owned' else self.state[a]
            s[k] = s.get(k, 0) + 1
        return s
