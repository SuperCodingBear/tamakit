# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Feature modules. Each module is a file here defining a subclass of Module; its `id` is the file name.

A module declares:
  id, title, description
  families   ('P1', 'P2') it supports; bases: specific base ids only (None = any of the families)
  params     parameter names with their defaults (the project file may override them)
  requires   other module ids that must be in the same project
  exports    labels other modules may branch to
  amends     modules whose placed words this module may change (each change checked with `expect`)
and implements plan(b, params) using the Builder API (see tamakit/compiler.py)."""
import importlib, pkgutil


class Module:
    id = ''; title = ''; description = ''
    families = ('P1', 'P2'); bases = None
    params = {}; requires = (); exports = (); amends = ()
    acknowledge = {}      # {(rule id, address): reason} for validator findings that are intended

    def plan(self, b, p):
        raise NotImplementedError


_REG = {}


def all_modules():
    if not _REG:
        for m in pkgutil.iter_modules(__path__):
            mod = importlib.import_module(f'{__name__}.{m.name}')
            for v in vars(mod).values():
                if isinstance(v, type) and issubclass(v, Module) and v is not Module and v.__module__ == mod.__name__:
                    inst = v(); inst.id = inst.id or m.name; _REG[inst.id] = inst
    return _REG


def get(mid):
    r = all_modules()
    if mid not in r: raise KeyError(f'unknown module {mid!r}; known: {", ".join(sorted(r))}')
    return r[mid]
