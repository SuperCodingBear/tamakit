# Rules (M6)

Rules let a project change how the game behaves at fixed points of the stock code, without writing assembly.

```json
{"use": "rules", "params": {
  "vars": {"meals": 1},
  "rules": [
    {"name": "secret evolution", "when": "evolved",
     "if":   [{"ram": "0x05D", "op": "==", "value": 2}, {"ram": "0x042", "op": "==", "value": 0},
              {"ram": ["0x046", "0x047"], "op": "<=", "value": 6, "bcd": true}],
     "then": [{"set": "0x05D", "value": 11}, {"set": "0x050", "value": 15}], "stop": true},
    {"name": "count meals", "when": "fed_meal", "then": [{"add": "var:meals", "value": 1}]}
  ]}}
```

## Hooks (found on the P1/P2 layouts by signature; each checked: no stock branch lands inside the replaced words)

| Hook | Runs | Site |
|---|---|---|
| tick | every pass of any main loop (egg, main screen, games, menus): start of the life scheduler | 0x0F00 |
| event | before an event is handled. M5C: 1 sleep, 2 attention call, 3 discipline call, 4 poop, 5 evolve, 6 die (0 none). A rule may change or clear M5C | 0x0307 |
| evolved | after the stock evolution choice (M5D new character, M50 new branch), before it is loaded: a rule may change both | 0x036D |
| fed_meal | a meal is eaten, before its hunger heart is added | 0x0733 |
| fed_snack | a snack is eaten, before its happy heart is added | 0x073A |

Not yet in the catalogue: medicine, cleaning, game end, death after the fact (death can be caught or cancelled through
`event` with M5C = 6). Each new hook needs a site that can be moved safely, found and checked the same way.

## Conditions (all must hold)

- `{"ram": A, "op": OP, "value": N}`: OP is `<`, `<=`, `==`, `!=`, `>`, `>=`. A is an address (`"0x04D"`), a list
  of addresses for a multi-nibble number (low nibble first, e.g. weight `["0x046", "0x047"]`), or `"var:name"`.
  `"bcd": true` when the RAM holds decimal digits (weight, clock).
- `{"ram": A, "op": OP, "ram2": B}`: compare two nibbles (`<`, `>=`, `==`, `!=`).
- `{"ram": A, "bit": 0-3, "is": 0 or 1}`.
- Randomness: the 36 Hz counter M5A (0-F) is a fair random nibble; the seconds digit M10 changes every second.

## Actions

- `{"set": A or [A...], "value": N}` (or a list of values, one per nibble)
- `{"add": A, "value": N, "max": M}`, `{"sub": A, "value": N, "min": M}`; add over several nibbles carries; `"wrap": true` wraps round
- `{"copy": A, "to": B}`
- `{"sound": "0x0AE"}`: start the sound sequence at that offset of page 0E (only if sound is switched on, as PlaySound)
- `"stop": true` on a rule: no later rules at this hook

## How it runs

Rules are compiled, not interpreted (decided 20 Dec): each rule becomes a few words of bank-1 code. No
interpreter has to fit into the ROM, a rule costs only its own words, and the validator checks the generated
code like any other. At a hook, the stock code calls a 4-word bank-0 entry (PUSH F; DI; PSET; JP) into bank 1,
which saves A, B, X, Y, runs the hook's rules, restores them and jumps to a bank-0 exit (POP F, then the two stock
words the hook replaced). The game carries on exactly as before. Stack: 15 nibbles more at a hook; RAM 0x0B0-0x0FF
is kept clear for it. Variables come from RAM no scenario ever touched (`tamakit/data/spare_ram.json`, about 115
nibbles per base), recorded in the ledger.

Space: each hook used costs 7-8 bank-0 words and about 20 bank-1 words plus its rules. The stock ROMs have about
20-40 free bank-0 words and almost no free bank 1, so rules need the `emulator16` target today; with several hooks
on P1, add `bank1_tables` (it frees about 600 bank-0 words). Fitting rules into 12 KB real-hardware builds needs
space found elsewhere (M11).

Not done: services that need bank-0 routines (drawing, text, keys) come with M7 (minigames); memory across
generations (RAM is cleared on restart; would need a change to the restart routine).

## Checked by tests/test_rules.py

- The poop-sickness mod rebuilt as rule data: eating with poop on screen makes the pet sick, without poop it does
  not, and the stock ROM does not with the same meals.
- A secret evolution with four conditions (no care mistakes, no discipline mistakes, weight 6 or less, after
  18:00): the baby becomes the secret character only when all hold, and its settings load; each single failing
  condition gives the stock choice.
- A variable counts meals; a rule starts a sound; all five hooks in one build, tick and event firing.
- `projects/examples/P1J_rules_demo.json` passes the validator and the play checks (no hang, nothing empty executed).
