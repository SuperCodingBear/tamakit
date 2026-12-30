"""Compile the three-reel and running-total language to TamaKit's two code generators."""

import json
from dataclasses import dataclass
from pathlib import Path

FORMAT = "tamakit-graphics/1"
SYMBOLS = ("skull", "cake", "bar", "heart", "seven")


def source():
    return json.loads((Path(__file__).resolve().parents[1] / "games/graphics/arcade.json").read_text())


def is_graphic(g):
    return isinstance(g, dict) and g.get("format") == FORMAT


def fields(obj, *keys):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ValueError("Expected exactly " + ", ".join(keys))


def lower(g):
    fields(g, "format", "slots", "twenty", "step", "pictures")
    if not is_graphic(g):
        raise ValueError("Expected " + FORMAT)
    slots, cards = g["slots"], g["twenty"]
    fields(slots, "initial", "tick", "button")
    fields(cards, "tick", "button", "target")
    if (slots["tick"], slots["button"], cards["tick"], cards["button"]) != (
        "advance_unlocked",
        "stop_next",
        "cycle_digit",
        "add_visible",
    ):
        raise ValueError("Only advance_unlocked/stop_next and cycle_digit/add_visible are supported")
    nums = slots["initial"]
    if (
        not isinstance(nums, list)
        or len(nums) != 3
        or any(type(v) != int or not 0 <= v <= 4 for v in nums)
        or nums[0] != 0
    ):
        raise ValueError("Three initial reel numbers 0..4 required, starting with zero")
    goal = cards["target"]
    if type(goal) != int or goal not in range(11, 92, 10):
        raise ValueError("Target must be 11, 21, 31, …, 91 to fit the decimal comparison")
    if type(g["step"]) != int or g["step"] not in (1, 3):
        raise ValueError("Step must be 1 or 3 to visit all five symbols and all eight digits")
    fields(g["pictures"], *SYMBOLS)
    for name, rows in g["pictures"].items():
        if (
            not isinstance(rows, list)
            or len(rows) != 16
            or any(not isinstance(x, str) or len(x) != 8 or set(x) - set(".#") for x in rows)
        ):
            raise ValueError(f"{name} needs 16 rows of eight dots or # marks")
    return Rules(tuple(nums), goal, g["step"], g["pictures"])


@dataclass(frozen=True)
class Rules:
    initial: tuple
    goal: int
    step: int
    pictures: dict

    @property
    def seed(self):
        return self.initial[1] + 16 * self.initial[2]

    def advance(self, period, axis="X"):
        """Increment modulo 5 or 8. A nibble add of 11 subtracts 5."""
        m = "M" + axis
        code = [("ADDI", m, self.step)]
        if period == 8:
            return code + [("ANDI", m, 7)]
        if period != 5:
            raise ValueError("Unsupported symbol period")
        return code + [("CPI", m, 5), ("JPC", "next"), ("LDI", m, 0) if self.step == 1 else ("ADDI", m, 11)]

    def spin(self, end, axis="X", period=5, label="roll"):
        # X or Y points to the first reel that hasn't been stopped.
        return [
            ("label", label),
            *self.advance(period, axis),
            ("label", "next"),
            ("INC" + axis,),
            ("CP" + axis + "L", end),
            ("JPNZ", label),
        ]

    def add(self, base, axis="X"):
        """Compute total + displayed digit in decimal, preserving carry across fragments."""
        m = "M" + axis
        ld = "LD" + axis
        load = [("LDM", "A", base + 2)] if base < 16 else [(ld, base + 2), ("LD", "A", m)]
        return [
            *load,
            (ld, base + 1),
            ("SET", 4),
            ("ADD", m, "A"),
            (ld, base),
            ("ADCI", m, 0),
            ("RST", 11),
            ("CPI", m, self.goal // 10),
        ]

    def portable(self, brakes=False):
        """Lower the same suffix rotation and exact-target rules to minigame JSON."""

        def cond(c, y, n=None):
            return ["if", c, y] + ([n] if n else [])

        def key(k, y):
            return cond(["key", k], y)

        read = [["read_keys"], key("C", [["quit"]]), cond(["idle_over"], [["exit"]])]

        def advance(v, period):
            return [["add", v, self.step], cond([">=", v, period], [["sub", v, period]])]

        def game(name, title, variables, pics, body, opening=None):
            return dict(
                name=name,
                title=title,
                vars=variables.split(),
                pictures=pics,
                start=[
                    ["start_checks"],
                    ["pet", "state", 5],
                    *(opening or [["pet", "draw"], ["intro"]]),
                    ["idle_reset"],
                    *body,
                    ["reward", "happy"],
                    ["react", "win"],
                    ["weight_down"],
                    ["end"],
                ],
            )

        lose = [["react", "lose"], ["end"]]
        bonus = [["reward", "happy"]]
        pics = {n: dict(rows=self.pictures[n]) for n in SYMBOLS}
        # Draw the first reel frame into the wipe buffer after the hearts screen.
        # Reuse the gameplay renderer so the transition costs only one extra call.
        reels = [
            *[["picture_n", list(pics), v, 2 + 10 * i, "top"] for i, v in enumerate("abc")],
        ]
        lock = [["add", "locked", 1], cond(["==", "locked", 3], [["break"]])]
        click = [["idle_reset"], ["beep"]]
        settle = []
        press = [key("B", click + lock)]
        if brakes:
            # One bank crossing for the entire frame. The reels overwrite
            # the centre of the payline, leaving ticks in the gaps.
            pics["rim"] = dict(rows=["#" * 32] + ["#" + "." * 30 + "#"] * 6
                               + ["#" * 32] * 2 + ["#" + "." * 30 + "#"] * 6 + ["#" * 32])
            reels.insert(0, ["picture", "rim", 0, "top"])
            # Count only steps already presented, including the final stop.
            settle = [cond(["!=", "coast", 0], [
                ["sub", "coast", 1], cond(["==", "coast", 0], lock)])]
            press = [cond(["and", ["key", "B"], ["==", "coast", 0]], [
                *click, ["set", "coast", ["random", 16]],
                cond([">=", "coast", 14], [["set", "coast", 5]], [
                    cond(["odd", "coast"], [["set", "coast", 2]], [["set", "coast", 1]])
                ])
            ])]
        slots = game(
            "slots3",
            "SLOTS",
            "a b c locked coast" if brakes else "a b c locked",
            pics,
            [
                ["set", "locked", 0],
                *([["set", "coast", 0]] if brakes else []),
                [
                    "loop",
                    [
                        ["clear"],
                        ["do", "reels"],
                        ["present"],
                        *settle,
                        *read,
                        *press,
                        *[cond(["<", "locked", i + 1], advance(v, 5)) for i, v in enumerate("ab")],
                        *advance("c", 5),
                        ["wait", 3],
                    ],
                ],
                ["wait", 24],
                cond(
                    ["==", "a", "b"],
                    [
                        cond(
                            ["==", "b", "c"],
                            [
                                cond(["==", "a", 0], [["penalty", "happy"], *lose]),
                                *bonus,
                                cond(["==", "a", 4], bonus * 2),
                            ],
                        )
                    ],
                    [cond(["and", ["!=", "b", "c"], ["!=", "a", "c"]], lose)],
                ),
            ],
            # Clear before hearts. Clearing inside the wipe resets its scroll offset.
            opening=[["clear"], ["intro", [
                *[["set", v, n] for v, n in zip("abc", self.initial)],
                ["do", "reels"],
            ]]],
        )
        slots["routines"] = {"reels": reels}
        twenty = game(
            "quick",
            str(self.goal),
            "t u card n",
            {},
            [
                ["set", "t", 0],
                ["set", "u", 0],
                ["set", "card", self.initial[1]],
                [
                    "loop",
                    [
                        ["clear"],
                        ["digit", "t", 8, "top"],
                        ["digit", "u", 16, "top"],
                        ["digit", "card", 12, "bottom"],
                        ["present"],
                        cond(
                            ["==", "t", self.goal // 10],
                            [
                                cond([">", "u", 1], [["wait", 24], *lose]),
                                cond(["==", "u", 1], [["wait", 24], *bonus, ["break"]]),
                            ],
                        ),
                        *read,
                        cond(
                            ["key", "B"],
                            [
                                ["idle_reset"],
                                ["beep"],
                                ["set", "n", "card"],
                                [
                                    "while",
                                    [">", "n", 0],
                                    [
                                        ["add", "u", 1],
                                        cond(["==", "u", 10], [["set", "u", 0], ["add", "t", 1]]),
                                        ["sub", "n", 1],
                                        ["wait", 1],
                                    ],
                                ],
                            ],
                            advance("card", 8),
                        ),
                        ["wait", 4],
                    ],
                ],
            ],
        )
        return [slots, twenty]


def terminal(value, goal):
    """The first score at or beyond the target is at most six above it."""
    return value.isdecimal() and goal <= int(value) <= goal + 6


def default():
    return lower(source())
