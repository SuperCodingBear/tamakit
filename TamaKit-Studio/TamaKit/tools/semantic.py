"""Private comparison index. Do not serialize the index, matches or decoded records."""

from pathlib import Path
from collections import Counter
import ast
import json
import re
from hashlib import sha256
from tamakit import (
    bases,
    compiler,
    digimon,
    isa,
    otherpets,
    petextras,
    petmaps,
    petrules,
    petsound,
    pictext,
    sound,
    sprites,
    studio_lab,
    tables,
)


def stable(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def chunks(v, n):
    for i in range(len(v) - n + 1):
        yield tuple(v[i : i + n])


def transpose(cols):
    return tuple(sum(((c >> bit) & 1) << i for i, c in enumerate(cols)) for bit in range(8))


def orientations(tile):
    return otherpets._variants(tile) | otherpets._variants(transpose(tile))


class Index:
    def __init__(self, root):
        self.records, self.labels, self.notes, self.tiles = set(), set(), set(), set()
        self.stats, self.source = {}, {}
        for key, (words, info) in compiler._scan_roms(str(root)).items():
            self.add(key, words, None)
        wanted = {d["original"]: k for k, d in studio_lab.catalog()["models"].items() if "project" not in d}
        for path in Path(root).glob("*.bin"):
            data = path.read_bytes()
            key = wanted.get(sha256(data).hexdigest())
            if key and key not in self.source:
                self.add(key, bases.words(data), path)
        if set(self.stats) != set(studio_lab.catalog()["models"]):
            raise ValueError("Missing exact local inputs")
        self.by_word = {}
        for w in self.source.values():
            for i, v in enumerate(w):
                self.by_word.setdefault(v, []).append((w, i))

    def picture(self, cols):
        for tile in chunks(cols, 8):
            if len(set(tile)) >= 4 and tile not in self.tiles:
                self.tiles.update(orientations(tile))

    def label(self, ids):
        if len(ids) >= 3 and len(set(ids)) >= 2:
            self.labels.add(tuple(ids))

    def add(self, key, w, path):
        self.source[key] = w
        pics = otherpets.pictures(w)
        for p in pics:
            self.picture(p["cols"])
        # Also cover columns outside the named menu labels.
        # Recover every inline column run, including split runs that do not
        # end in RETD and those starting after a position instruction.
        runs = []
        i = 0
        while i < len(w):
            start = i
            while i < len(w) and w[i] >> 8 == 9:
                i += 1
            if i > start and i < len(w) and w[i] >> 8 == 1:
                i += 1
            if i - start >= 4:
                cols = [x & 255 for x in w[start:i]]
                runs.append(cols)
                self.picture(cols)
            if i == start:
                i += 1
        stats = dict(picture_runs=len(pics), tiles=0, inline_runs=len(runs))
        branches = []
        songs = []
        glyphs = []
        lines = []
        if path is None:
            for n in range(sprites.TILE_LO, sprites.TILE_HI + 1):
                if sprites.is_tile(w, n):
                    self.picture(sprites.tile_cols(w, n))
                    stats["tiles"] += 1
            glyphs = [otherpets.cols_of(rows) for rows in tables.CODECS["glyphs"].decode(w)["glyphs"].values()]
            lines = [[int(x, 16) for x in ids] for ids in tables.CODECS["texts"].decode(w)["strings"].values()]
            songs = [sound.decode(w, at) for at in sound.STOCK]
            branches = tables.CODECS["evolution"].decode(w)["branches"]
            for entry in tables.CODECS["settings"].decode(w)["characters"]:
                if len(entry) > 3:
                    self.records.add(stable(entry))
        else:
            pm = petmaps.find(path.read_bytes())
            branches = petrules.evolution(pm, w)
            _, cfg = petextras._sound_cfg(pm, str(path))
            music = petsound.nib_survey(w, cfg)
            glyphs = [pictext.current(w, g) for g in digimon.words(pm.version)]
            songs = [sound.parse(x["notes"]) for x in music]

        for cols in glyphs:
            self.picture(cols)
        for v in lines:
            self.label(v)
        for song in songs:
            if song:
                self.notes.add(tuple(map(tuple, song)))
        count = 0
        for b in branches:
            rules = b.get("entries", b.get("rules", []))
            if rules:
                self.records.add(stable(b))
            for r in rules:
                count += 1
                self.records.add(stable(r))
                if "conditions" in r:
                    self.records.add(
                        stable(
                            dict(
                                becomes=r.get("becomes"),
                                conditions=[{k: v for k, v in c.items() if k != "at"} for c in r["conditions"]],
                            )
                        )
                    )
        stats.update(evolution=count, jingles=len(songs), glyphs_or_drawn_words=len(glyphs), label_runs=len(lines))
        if not count or not songs or not pics:
            raise ValueError("Incomplete profile " + key)
        self.stats[key] = stats

    def sound_match(self, v):
        if isinstance(v, str):
            try:
                v = sound.parse(v)
            except (ValueError, TypeError, sound.SoundError):
                return False
        if not isinstance(v, (tuple, list)) or not v:
            return False
        if not all(
            isinstance(x, (list, tuple))
            and len(x) == 2
            and (x[0] is None or type(x[0]) == int)
            and type(x[1]) == int
            for x in v
        ):
            return False
        seq = tuple(map(tuple, v))
        return seq in self.notes or any(x in self.note_parts for x in chunks(seq, 4))

    @property
    def note_parts(self):
        if not hasattr(self, "_parts"):
            self._parts = {p for seq in self.notes for p in chunks(seq, 4)}
        return self._parts

    def compare(self, v, hit, field=""):
        if isinstance(v, dict):
            if ("character" in v or "conditions" in v or "branch" in v) and stable(v) in self.records:
                hit("decoded stock record")
            for k, x in v.items():
                self.compare(x, hit, str(k))
        elif isinstance(v, (list, tuple)):
            if v and all(isinstance(x, str) and re.fullmatch("[0-9A-Fa-f]{2}", x) for x in v):
                if tuple(int(x, 16) for x in v) in self.labels:
                    hit("stock glyph string")
            if (
                field in ("glyphs", "cells", "strings")
                and all(type(x) == int for x in v)
                and tuple(v) in self.labels
            ):
                hit("stock glyph string")
            if len(v) >= 4 and self.sound_match(v):
                hit("stock note timing")
            for x in v:
                self.compare(x, hit)
        if field in ("notes", "melody", "jingle") and self.sound_match(v):
            hit("stock note timing")

    def relative(self, mapping):
        if not 3 <= len(mapping) <= 128 or not all(
            type(k) == type(v) == int and 0 <= v <= 4095 for k, v in mapping.items()
        ):
            return False
        if len(set(mapping.values())) < 3:
            return False
        first = min(mapping, key=lambda k: len(self.by_word.get(mapping[k], ())))
        return any(
            all(0 <= i + k - first < len(w) and w[i + k - first] == v for k, v in mapping.items())
            for w, i in self.by_word.get(mapping[first], ())
        )

    def assembly(self, node, scan, hit, stats):
        # Assemble closed programs independently. For dynamic programs also scan
        # every uninterrupted sequence of literal instructions between operands.
        ins = []
        for child in node.elts:
            row = None
            if isinstance(child, (ast.List, ast.Tuple, ast.Call)):
                expr = child.args if isinstance(child, ast.Call) else child.elts
                if expr and isinstance(expr[0], ast.Constant) and isinstance(expr[0].value, str):
                    try:
                        row = tuple(ast.literal_eval(x) for x in expr)
                        if (
                            isinstance(child, ast.Call)
                            and isinstance(child.func, ast.Name)
                            and child.func.id == "L"
                        ):
                            row = ("label", row[0])
                        if not (row[0] in isa.BY_NAME or row[0] in isa.ALIASES or row[0] in ("label", "WORD")):
                            row = None
                    except (ValueError, TypeError):
                        pass
            ins.append(row)
        if len(ins) >= 2 and all(ins):
            try:
                out = isa.assemble(ins, 0)[0]
            except (ValueError, TypeError, KeyError, IndexError, AttributeError, AssertionError):
                pass
            else:
                stats["programs"] += 1
                scan(out)
                return
        out = []
        for row in ins + [None]:
            if row and row[0] == "label":
                continue
            if row:
                try:
                    v = isa.encode(row[0], row[1:])
                except (ValueError, TypeError, KeyError, IndexError, AttributeError, AssertionError):
                    pass
                else:
                    out.append(v)
                    continue
            if len(out) >= 2:
                stats["fragments"] += 1
                scan(out)
            out = []
