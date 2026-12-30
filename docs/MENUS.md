# Menus (M8)

The `menus` module makes the main menu data. It does two things:
- gives any main-menu icon another action;
- adds list menus.

A list menu shows two lines a page, like MEAL / SNACK:
- **A** moves the arrow (down, then on to the next page, round to the first);
- **B** runs the line's action;
- **C** goes back to the icons.

While a list is open, the pet's life goes on. An attention call or the stock idle time-out leaves the list, exactly
as the stock menus do.

```json
{"use": "menus", "params": {
  "icons": {"game": "list:play", "status": "list:info", "lights": "list:lights"},
  "games_return": "play",
  "lists": {
    "play":   {"entries": [{"text": "GUESS", "do": "stock:game"}, {"text": "HI-LO", "do": "MG_hilo"},
                           {"text": "REACT", "do": "MG_react"}, {"text": "BACK", "do": "back"}], "asleep": "back"},
    "info":   {"entries": [{"text": "STATS", "do": "stock:status"}, {"text": "LIGHT", "do": "list:lights"}]},
    "lights": {"entries": [{"text": "ON", "do": "lights_on"}, {"text": "OFF", "do": "lights_off"}],
               "start": {"ram": "0x04B", "odd": 0, "even": 1}}}}}
```

## Icons

The icons are `food`, `lights`, `game`, `medicine`, `toilet`, `status` and `discipline`, in the stock jump table at
0x0700. The 8th LCD icon, attention, is a status light and cannot be chosen. An icon left out, or set to `"stock"`,
keeps the base's own handler.

## Actions

| Action | What it does |
|---|---|
| `stock:<icon>` | that icon's stock handler (any icon, e.g. `stock:status` from a list) |
| `meal`, `snack` | stock feeding with that choice (remembered in M73 as the food menu's last choice) |
| `lights_on`, `lights_off` | the stock lights switch (turning off counts as the night's lights) |
| `list:<name>` | open another list (lists can open lists) |
| `back` | back to the icons, same icon selected |
| any label | code from another module: `MG_<game>` for a compiled game, `GMenu`, ... |

## Foods of your own (24 Dec)
`"foods": {"cake": {"as": "snack", "happy": 1, "weight": 2}, "soup": {"as": "meal", "hunger": 2}}`, used in a list as
`{"text": "CAKE", "do": "food:cake"}`.
- **What happens:** a food notes itself in a RAM nibble and runs the stock meal or snack, so the animation, the stock heart and weight, and the secrets' counting all happen. Rules on `fed_meal` / `fed_snack` then add its extras: 0-3 hearts and 0-9 weight.
- **Needs** the rules module after menus.
- **Tested:** tests/test_foods.py, in the emulator from a food list: CAKE ends at 2 happy hearts and +4 weight, SOUP at 3 hunger hearts; MEAL and SNACK stay stock.
- **In the app:** the Menus page has a Foods table, and lists offer "feed …" for each food and "show scene …" for each scene.

## Lists

- **`entries`:** 1-15 lines. Each line has a name and a `do` action. The name is one of:
  - `"text"`: up to 5 letters, digits, space or `- ! ? .`, drawn in the 4 x 7 menu font;
  - `"stock_text": [address, line]`: a line of a stock two-line text, e.g. `["0x0BE8", 0]` = MEAL in the base's own
    letters;
  - `"glyphs"`: 3 small-graphic ids.
- **`start`:** where the arrow starts.
  - A number.
  - `{"ram": "0x073"}`: a RAM nibble used as the line number.
  - `{"ram": "0x04B", "odd": 0, "even": 1}`: a line chosen by whether the nibble is odd.
- **`asleep: "back"`:** a sleeping pet does not open the list (as the stock food menu).
- **`games_return`:** the list that compiled games go back to when they end (instead of `game_menu`).

A list is generated as a program of the minigame language (`kind: "menu"`). The compiler, the optimizer and the
validator check it like any game. Each page is one 24 x 16 picture in bank 1; the arrow is the stock arrow graphic.
The code goes in bank 0: 70-80 words a list in the demo (2-4 lines). Lists therefore need a 16 KB build;
on P1, add `bank1_tables` for bank-0 room.

New in the language for this: `goto`, `asleep`, `event_due`, `"kind": "menu"` (no start checks) and `"ram"` (named
RAM nibbles).

## Exit check (tests/test_menus.py, 29 checks)

**Stock menus rebuilt as data.** `projects/menus/P1J_stock_menus_as_data.json` replaces the stock food (MEAL /
SNACK) and lights (ON / OFF) menus with lists. They use the base's own letters, the remembered food choice and the
current lights state.

It is compared with `P1J_reference.json` (the same build without the menus) in ten key sequences:
- C;
- idle;
- A then idle;
- meal;
- snack;
- a remembered choice;
- lights on / off.

Each second, these stay the same:
- the selected icon;
- the idle timer;
- hunger;
- happy;
- lights;
- the last food;
- weight.

The screens are identical, except that the arrow moves up to half a second later after A (the list redraws on its
next pass). All 15 baseline scenarios pass with the same observations, including the LCD test mode.

**Custom demo.** `projects/menus/P1_custom_menus_demo.json`, on retail English P1:
- **Game icon:** opens PLAY, 4 lines on 2 pages: GUESS (stock), HI-LO and REACT (compiled), BACK. After a compiled
  game ends, play returns to PLAY.
- **Status icon:** opens INFO: STATS (the stock status pages) or LIGHT (the lights list: a list opening a list).
- **Lights icon:** a typed ON / OFF list. Its arrow starts on the current state.

All of this is checked in the emulator. Both projects pass the validator and the play checks.

## Limits and open items

- **P2:** lists work in principle (same routines and table), but a P2 base has no room in bank 0 without a P2 table
  move. A P2J food list alone does not fit (70 free words in 12 scraps).
- **The icon row itself:** which icons can be chosen and their order are still the stock ones. The cursor logic
  (0x0508) skips nothing; hiding or adding icons would change LCD segments and that loop.
- **Original size (12 KB):** lists cannot be used in 12 KB builds (their pictures need bank-1 space). Icon remapping alone
  (an icon to another stock handler or to a game) costs the 2 words of its table entry, plus a 3-word stub for
  `meal` / `snack` / `lights_*`.
