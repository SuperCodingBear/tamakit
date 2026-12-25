# Care meters of your own

Module `care_meters` (Menus page, "Care meters"): up to 6 meters the stock pet does not have, each 0-15.

- **Falls:** by `by` every `every` minutes while awake.
- **Rises** (or falls, with a negative number) with what you choose:
  - minutes asleep (`asleep: {every, by}`);
  - `meal`, `snack`, `game`;
  - `cleaned` (the poop went), `medicine` (it got well), `scolded` (the discipline meter went up).
- **A new egg** starts each meter at `start`.
- **Secrets** read meters: `{"type": "meter", "name": "energy", "op": ">=", "value": 10}`.
- **The status screen** `MG_meters` (each meter's name and value; A next, C done) is built when the game menu lists it.

```json
{"use": "care_meters", "params": {"meters": [{"name": "energy", "start": 15, "falls": {"every": 10, "by": 1},
  "rises": {"asleep": {"every": 5, "by": 1}, "snack": 2, "game": -3}}]}}
```
The meters are rules (the rules module after this one) and live in spare RAM. Each change is two rules, the limit
first: the check that keeps the meter within 0-15 must not see the change it guards.

**Tested:** tests/test_care_meters.py, in the emulator on P1J:
- full at hatching, then down by 3 each minute while awake;
- +5 from a real snack;
- a secret on "energy ≥ 12" (and not with low energy);
- the status screen from the game menu.
