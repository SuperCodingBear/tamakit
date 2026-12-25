# Projects to try

Open one in the app (**Open**), press **Build**, then **Download the ROM** and load it in TamaTool. You can also press **Play** to play it in the app.

| Project | What to look for |
|---|---|
| P1J_eggs_with_pictures, P2J_eggs_with_pictures | **Egg screen at power-on:** four eggs, chosen with A and picked with B. Spotty, Stripy and Starry have their own pictures; Plain is the stock egg. **While it incubates:** the main screen shows the same picture (press B on the clock screen). **Hatching:** Plain hatches Marutchi. **Evolution:** Stripy's baby becomes character 11 at its first evolution. **After a death:** restart with A+C and the egg screen comes back. These need 16 KB. |
| P1-EN_two_editions_egg_pictures | Both English P1 releases in one ROM (needs both ROMs). Egg A shows spots and egg B stars, on the egg screen and while they incubate. 16 KB. |
| P1J_clock_24h_bottom_own_marks | 24-hour time in the lower half, one column left, with diamond seconds marks at the top right. 12 KB. |
| P1-EN_clock_12h_shift_right_no_bar | 12-hour time two columns to the right, with no seconds bar. 12 KB. |
| P2J_clock_24h_bottom_no_bar | P2 clock with 24-hour time in the lower half, no seconds bar. 12 KB. |
| P1J_built_games_fall_and_two | Game menu with DROPS, HAIL and DUO. **DROPS and HAIL:** things fall down three lanes; A moves left, B moves right. Catch the drops; dodge the rocks and the hail (HAIL sends two at a time). **DUO:** two rocks at a time; B jumps. C quits. 16 KB. |
| P2J_built_games_fall_and_two | DROPS and HAIL on P2 (P2's second half has room for two). 16 KB. |
| P1J_built_game_simon, P2J_built_game_simon | SIMON, a memory game. The pet shows marks (A left, B middle, C right), one more each round, each with a beep. Repeat them with A, B and C. Five rounds; three won give a happy heart. 16 KB. |

These files are written by `tools/make_try_these.py`. `tests/test_try_these.py` builds each one and runs the validator and play checks.
