# Evolution tree and eggs

## The Evolution tree page (app, advanced mode)
One page for the whole tree:
- **Eggs:** add up to four, name them, and pick each egg's baby.
- **Tree per egg:** a tab for each egg shows everything that egg can grow into, with every way there in words.
  - Ways are listed in the order the game tries them. First the secrets (★) and secret paths (◆, a set line of characters once the care held), in the order of their modules in the project; then the evolution table's ways (care and discipline mistakes), top to bottom.
  - **Order matters:** between a secrets module and a secret_path module, the first in the list takes the pet when both hold. In the emulator, with path first the baby went down the path; with secrets first it became the secret.
  - A character already shown is marked "as above". A character on two branches gets the branch number.
- **+ Add a way:** opens a new secret that grows out of that character, from that egg only when there are several eggs. Any condition the secret engine knows can be used (docs/SECRETS.md). **Edit** opens an existing secret.
- **Space:** the number of secrets (12 at most), the evolution table's rules, and the words the eggs, secrets, rules and tables modules take (from the room check), with what is cheap.


## The `eggs` module (P1 and P2, all bases)
```json
{"use": "eggs", "params": {"eggs": [{"name": "Sun egg", "baby": 1}, {"name": "Moon egg", "baby": 1}, {"baby": 2}]}}
```

**Parameters**
- 2-4 eggs, each `baby` = character 1-13.
- `branch` (optional) is the evolution-table branch it starts on. The default is the branch that character has in the table: 0 for the baby, 1 for Marutchi on P1. So a pet hatched as Marutchi grows up as Marutchi does.

**The egg screen**
- It replaces the wait for B on the power-on clock screen (0x0984) and the wait after a death (0x0222).
- It shows the egg, arrows and the egg's number (1-4, top right). A goes to the next egg (wrapping), B picks it.
- A is ignored while C is held: without that, the A+C restart after a death moved straight to egg B (seen in the emulator).

**Choice and hatching**
- The choice is kept in M0A as 0, 2, 4 or 6.
- Secrets read it with `{"type": "egg", "value": "A"…"D"}`.
- **Hatching:** P1J/P2J 0x0FF9 `LDX 0x5D; LBPX 0x11` sets character 1, state 1. The same words are on the P1/P2 layouts. This module jumps from there to a block that writes the chosen egg's branch (M50), character (M5D) and state 1, then continues at 0x0FFB as the game does.

**Cost (room check, P1J):** 66 words of main code for two eggs, 71 for three, 76 for four.

**Each egg its own look**
- Any egg can look like a scene of your own. On the tree page, "looks like" on its row sets a scenes background `{"scene": "...", "egg": "B"}` (`"egg": true` = every egg).
- **On the egg screen:** the scenes module adds a routine (ScnEgg) that picks the scene straight from M0A, because no rules run there. The egg screen calls it in place of the stock egg drawing. The arrows and the number are drawn over it as before.
- **While incubating:** the main screen's background rule shows the same scene, with the egg condition added.
- An egg without its own scene is the stock egg. After hatching, the baby is drawn as usual.
- **Cost:** each picture is a scene (its pieces in bank 1, so 16 KB builds), plus a few bank-0 words per egg.

**Found on the way**
- **RAM order bug:** the minigames' random seed (and anything else picking spare RAM) could take M0A when the eggs module came later in the list. The egg modules now reserve M0A before any module plans (`ram_first` in the compiler).
- **Scenes without a game menu:** the shared minigame code ended a game by jumping to the game menu, so a project with scenes but no game menu failed to link. Without a game menu, the end now goes back as Quit does.
