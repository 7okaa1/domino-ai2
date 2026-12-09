# Domino - Egyptian Edition (Domino-AI)

A complete two-player Domino game (double-six set) with an Egyptian-styled
pygame GUI and a heuristic AI opponent.

## Project structure

```text
Domino-AI/
│
├── main.py                 # entry point:  python main.py
│
├── game/                   # game layer (rules, no AI, no GUI)
│   ├── domino.py           # Domino_Tile, Domino_Deck (boneyard)
│   ├── player.py           # Player (human / ai)
│   ├── board.py            # Domino_Board (chain + open ends)
│   ├── game_engine.py      # rules: legal moves, validation, draw/pass, winner
│   └── game_manager.py     # facade used by the GUI: rounds, turns, scores, AI hook
│
├── ai/                     # AI layer
│   ├── heuristic.py        # heuristic evaluation + Greedy Best-First Search
│   ├── MinMax.py           # Minimax + Alpha-Beta (opponent hand sampled, never read)
│   └── agent.py            # Domino_AI: medium = greedy, hard = minimax
│
├── gui/                    # GUI layer (pygame)
│   ├── theme.py            # palette, texts, fonts, procedural art
│   ├── components.py       # Button, tile drawing helpers
│   ├── menu.py             # splash / main menu / difficulty / target score / rules
│   └── game_screen.py      # table, board snake layout, hands, boneyard
│
└── tests/
    ├── test_game.py        # deck, moves, winner, blocked game, tie fix, target score
    ├── test_ai.py          # agent, heuristic, minimax, imperfect information
    └── test_gui.py         # menu, rendering, full rounds, matches to target, draw round
```

## How to run

```bash
pip install pygame          # the only dependency
python main.py              # launch the game
```

## How to test

```bash
python -m unittest discover -s tests -v
```

## Rules implemented

- Double-six set: 28 tiles, 7 per player, 14 in the boneyard.
- The highest double opens (heaviest tile if nobody holds a double).
- Tiles match either open end of the chain (Left / Right).
- No legal move: draw from the boneyard. Boneyard empty: pass.
- First player to empty the hand wins the round and scores the opponent's pips.
- Blocked game: lowest remaining pip total wins.
- Blocked game with equal points: the round is a draw (no points) and a new
  round is dealt - the game never loops on passes.
- Rounds repeat until a player reaches the total score of the match.

## Total score of the game

A match is played to a **total score**: rounds repeat until one player's
cumulative score reaches the target.

- **151** - the classic dominoes target (default)
- **80 / 120 / 150 / 180** - chosen on the start screen
  (Quick match / Short match / Long match / Marathon)

The choice appears in the menu after the mode (and, in Player vs AI, after
the difficulty). The in-game HUD shows "First to N" next to the score;
the round-end screen shows the running match score; reaching the target
crowns the match winner and "New match" resets the scores.

Internally: `Game_Manager(game_mode, difficulty, target_score=151)` owns
the match state (`is_match_over` / `get_match_winner` / `new_match`) and
mirrors it into the engine's `Total_score_of_game` after every round.

## AI

- **Medium** - Greedy Best-First Search over the heuristic evaluation
  (hand availability after the move + double bonus).
- **Hard** - Minimax with Alpha-Beta pruning (depth 3, 3 sampled opponent
  hands, 1 s budget). The hidden opponent hand is never read: the search
  samples plausible hands from the tiles the AI cannot see.
