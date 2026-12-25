#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Write the reference minigame programs games/guess.json, cards.json, slots.json ,
taking the card and reel pictures from the shipped art. usage: python3 tools/gen_ref_games.py"""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.modules.cards_hilo import SHAPES, BACK
from tamakit.modules import _legacy
GS = _legacy.get('game_slots')
card = lambda inner: ['........', '........', '.######.'] + ['#' + r + '#' for r in inner] + ['.######.', '........', '........']
def W(path, prog): json.dump(prog, open(os.path.join(REPO, 'games', path), 'w'), indent=1); print('wrote', path)

end_of_game = [["score", "wins", 5],
               ["if", [">=", "wins", 3], [["reward", "happy"], ["react", "win"]], [["react", "lose"]]],
               ["weight_down"], ["end"]]

W('guess.json', {
 "name": "guess", "title": "GUESS",
 "about": "The stock left / right game: guess which way the pet will look (A left, B right). The outcome is decided by the stock routine and the character's odds; 5 rounds, 3 wins = +1 happy heart.",
 "vars": ["rounds", "wins", "guess", "outcome", "suspense"],
 "start": [
  ["start_checks"], ["pet", "state", 5], ["pet", "draw"], ["intro"],
  ["set", "rounds", 5], ["set", "wins", 0],
  ["while", [">", "rounds", 0], [
   ["set", "guess", 0],
   ["if", ["round_win"], [["set", "outcome", 1], ["set", "suspense", "suspense_win"]], [["set", "outcome", 0], ["set", "suspense", "suspense_lose"]]],
   ["pet", "state", 5], ["read_keys"], ["idle_reset"],
   ["loop", [
    ["sound", "0x97"], ["pet", "draw"],
    ["if", ["==", "guess", 1], [["glyph", 38, 0, "bottom"]]], ["if", ["==", "guess", 2], [["glyph", 39, 24, "bottom"]]],
    ["pet", "overlays"],
    ["read_keys"],
    ["if", ["or", ["key", "C"], ["idle_over"]], [["quit"]]],
    ["if", ["==", "guess", 0], [["if", ["key", "A"], [["set", "guess", 1]]], ["if", ["key", "B"], [["set", "guess", 2]]]]],
    ["if", ["!=", "guess", 0], [["sub", "suspense", 1], ["if", ["==", "suspense", 0], [["break"]]]]]
   ]],
   ["beep"], ["clear"],
   ["if", ["or", ["and", ["==", "outcome", 1], ["==", "guess", 2]], ["and", ["==", "outcome", 0], ["==", "guess", 1]]],
    [["pet", "look_right"]], [["pet", "look_left"]]],
   ["if", ["==", "guess", 1], [["glyph", 38, 0, "bottom"]], [["glyph", 39, 24, "bottom"]]], ["pet", "overlays"],
   ["wait", 41],
   ["if", ["==", "outcome", 1], [["add", "wins", 1], ["react", "win"]], [["react", "lose"]]],
   ["sub", "rounds", 1]
  ]]] + end_of_game})

faces = {f'f{s}': {"rows": card(SHAPES[s])} for s in range(4)}
baby = lambda: ["if", ["odd", "seconds"], [["picture", "baby_r", 12, "bottom"]], [["picture", "baby_l", 12, "bottom"]]]
W('cards.json', {
 "name": "cards", "title": "CARDS",
 "about": "Card Match (as the hand-written CARDS): two face-down cards with different pictures; A moves the arrow, B picks. Your card turns over on the left, the baby looks, then the card the baby picked at random turns over on the right: the same picture = round won. 5 rounds, 3 wins = +1 happy heart.",
 "vars": ["rounds", "wins", "pick", "cpu", "s0", "s1", "my", "cs"],
 "routines": {"table": [["clear"], ["picture", "back", 2, "top"], ["picture", "back", 22, "top"]]},
 "pictures": dict(back={"rows": card(BACK)}, **faces,
                  baby_l={"pose_of": 1, "pose": 0, "crop": [4, 12], "band": "bottom"},
                  baby_r={"pose_of": 1, "pose": 0, "mirror": True, "crop": [4, 12], "band": "bottom"}),
 "start": [
  ["start_checks"], ["set", "pick", 0],
  ["do", "table"], ["glyph", 38, 12, "top"], ["picture", "baby_l", 12, "bottom"], ["intro"],
  ["set", "rounds", 5], ["set", "wins", 0],
  ["while", [">", "rounds", 0], [
   ["idle_reset"], ["do", "table"],
   ["loop", [
    ["if", ["==", "pick", 0], [["glyph", 38, 12, "top"]], [["glyph", 39, 12, "top"]]],
    baby(), ["present"],
    ["read_keys"],
    ["if", ["key", "C"], [["quit"]]], ["if", ["idle_over"], [["exit"]]],
    ["if", ["key", "A"], [["beep"], ["if", ["==", "pick", 0], [["set", "pick", 1]], [["set", "pick", 0]]]]],
    ["if", ["key", "B"], [["break"]]]
   ]],
   ["beep"],
   ["set", "s0", ["random", 4]],
   ["set", "s1", ["random", 3]], ["add", "s1", 1], ["add", "s1", "s0"], ["if", [">=", "s1", 4], [["sub", "s1", 4]]],
   ["set", "cpu", ["random", 2]],
   ["if", ["==", "pick", 0], [["set", "my", "s0"]], [["set", "my", "s1"]]],
   ["if", ["==", "cpu", 0], [["set", "cs", "s0"]], [["set", "cs", "s1"]]],
   ["clear"], ["picture_n", ["f0", "f1", "f2", "f3"], "my", 2, "top"], ["picture", "back", 22, "top"], ["picture", "baby_l", 12, "bottom"], ["present"], ["wait", 32],
   ["picture_n", ["f0", "f1", "f2", "f3"], "cs", 22, "top"], ["picture", "baby_r", 12, "bottom"], ["present"], ["wait", 32],
   ["if", ["==", "my", "cs"], [["add", "wins", 1], ["react", "win"]], [["react", "lose"]]],
   ["sub", "rounds", 1]
  ]]] + end_of_game})

W('hilo.json', {
 "name": "hilo", "title": "HI-LO",
 "about": "Higher or lower (as the hand-written HI-LO): a number 1-9 shows; A = the next one is lower, B = higher. 5 rounds, 3 right = +1 happy heart.",
 "vars": ["rounds", "wins", "left", "right", "r", "guess"],
 "pictures": {"baby_l": {"pose_of": 1, "pose": 0, "crop": [4, 12], "band": "bottom"},
              "baby_r": {"pose_of": 1, "pose": 0, "mirror": True, "crop": [4, 12], "band": "bottom"}},
 "start": [
  ["start_checks"], ["set", "left", ["random", 8]], ["add", "left", 1],
  ["clear"], ["digit", "left", 0, "top"], ["picture", "baby_l", 12, "bottom"], ["intro"],
  ["set", "rounds", 5], ["set", "wins", 0],
  ["while", [">", "rounds", 0], [
   ["idle_reset"], ["set", "guess", 0], ["clear"], ["digit", "left", 0, "top"],
   ["while", ["==", "guess", 0], [
    baby(), ["present"],
    ["read_keys"],
    ["if", ["key", "C"], [["quit"]]], ["if", ["idle_over"], [["exit"]]],
    ["if", ["key", "A"], [["set", "guess", 1]]], ["if", ["key", "B"], [["set", "guess", 2]]],
    ["if", ["==", "guess", 0], [["sound", "0x97"], ["wait", 8]]]
   ]],
   ["beep"],
   ["set", "r", ["random", 8]], ["add", "r", 1],
   ["set", "right", "left"], ["add", "right", "r"],
   ["if", ["or", [">=", "right", 10], ["<", "right", "left"]], [["add", "right", 7]]],
   ["digit", "right", 24, "top"], ["picture", "baby_r", 12, "bottom"], ["present"], ["wait", 32],
   ["if", ["or", ["and", ["==", "guess", 2], ["<", "left", "right"]], ["and", ["==", "guess", 1], [">", "left", "right"]]],
    [["add", "wins", 1], ["react", "win"]], [["react", "lose"]]],
   ["set", "left", "right"], ["sub", "rounds", 1]
  ]]] + end_of_game})

FRAME_L = ['.##.', '.#..', '.#..', '.#..', '.#..', '.#..', '.#..', '.###', '.###', '.#..', '.#..', '.#..', '.#..', '.#..', '.#..', '.##.']
FRAME_M = ['####'] + ['....'] * 6 + ['####'] * 2 + ['....'] * 6 + ['####']   # only cols 11 / 20 stay: the gaps between reels
syms = {f'sym{s}': {"rows": (lambda t: t[0] + t[1])(GS.window(GS.SYMBOLS[s]))} for s in range(5)}
step = lambda r: ["if", ["==", r, 4], [["set", r, 0]], [["add", r, 1]]]
coast = [["set", "coast", ["random", 8]],
         ["if", ["==", "coast", 7], [["set", "coast", 5]], [["set", "coast", ["random", 2]], ["add", "coast", 1]]]]
W('slots.json', {
 "name": "slots", "title": "SLOTS",
 "about": "Three reels (7, cake, skull, BAR, heart), as the hand-written SLOTS. B stops the next reel (it coasts 1-2 more symbols, now and then 5); after 15 s idle the reels stop by themselves; C gives up (the reels stop one by one, the result counts, the game leaves quietly). 777 = happy full, three of a kind = +2 hearts, a pair = +1, three skulls = happy empty and an attention call, two skulls = -1 heart.",
 "vars": ["r0", "r1", "r2", "stopped", "coast", "quiet", "pair"],
 "routines": {"reels": [["picture_n", ["sym0", "sym1", "sym2", "sym3", "sym4"], r, x, "top"] for r, x in (("r0", 3), ("r1", 12), ("r2", 21))]},
 "pictures": dict(syms, frame_l={"rows": FRAME_L}, frame_r={"rows": [r[::-1] for r in FRAME_L]}, frame_m={"rows": FRAME_M}),
 "start": [
  ["start_checks"],
  ["set", "r0", ["random", 5]], ["set", "r1", ["random", 5]], ["set", "r2", ["random", 5]],
  ["set", "stopped", 0], ["set", "coast", 0],
  ["clear"], ["intro", [["picture", "frame_l", 0, "top"], ["picture", "frame_m", 8, "top"], ["picture", "frame_m", 20, "top"], ["picture", "frame_r", 28, "top"]]
            + [["do", "reels"]]],
  ["idle_reset"],
  ["loop", [
   ["if", ["==", "stopped", 3], [["break"]]],
   ["if", ["<", "stopped", 1], [step("r0")]], ["if", ["<", "stopped", 2], [step("r1")]], step("r2"),
   ["if", ["!=", "coast", 0], [["sub", "coast", 1], ["if", ["==", "coast", 0], [["add", "stopped", 1]]]]],
   ["do", "reels"], ["present"], ["wait", 1],
   ["read_keys"],
   ["if", ["key", "C"], [["set", "idle", 0]]],
   ["if", ["==", "coast", 0],
    [["if", ["idle_over"], coast, [["if", ["key", "B"], [["idle_reset"], ["beep"]] + coast]]]]]
  ]],
  ["wait", 32],
  ["if", ["idle_over"], [["set", "quiet", 1]], [["set", "quiet", 0]]],
  ["if", ["and", ["==", "r0", "r1"], ["==", "r1", "r2"]],
   [["if", ["==", "r0", 0], [["set", "happy", 12], ["reward", "happy"], ["react", "win", "0xAE"]],
     [["if", ["==", "r0", 2], [["set", "happy", 0], ["set", "event", 2], ["react", "lose", "0xBF"]],
       [["reward", "happy"], ["reward", "happy"], ["react", "win"]]]]]],
   [["set", "pair", 9],
    ["if", ["==", "r0", "r1"], [["set", "pair", "r0"]]], ["if", ["==", "r1", "r2"], [["set", "pair", "r1"]]], ["if", ["==", "r0", "r2"], [["set", "pair", "r0"]]],
    ["if", ["==", "pair", 9], [["react", "lose"]],
     [["if", ["==", "pair", 2], [["penalty", "happy"], ["react", "lose"]], [["reward", "happy"], ["react", "win"]]]]]]],
  ["weight_down"],
  ["if", ["==", "quiet", 1], [["exit"]], [["end"]]]
 ]})
