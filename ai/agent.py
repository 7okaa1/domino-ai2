"""AI agent: chooses moves for the computer player.

Medium -> Greedy Best-First Search over the heuristic evaluation.
Hard   -> Minimax with Alpha-Beta pruning; the hidden opponent hand is
          modelled by sampling from the unseen tiles (never read directly).

The agent receives the engine and the AI player and may only use
Game_Engine.get_legal_moves() and Game_Engine.get_ai_game_state()
(own hand + public information).
"""
from ai.heuristic import Domino_Heuristic
from ai.MinMax import MinMax

DIFFICULTY_LEVELS = {
    "medium": {"label": "Medium", "algo": "greedy"},
    "hard": {
        "label": "Hard",
        "algo": "MinMax",
        "depth": 3,
        "samples": 3,
        "time": 1.0,
    },
}


class Domino_AI:
    def __init__(self, heuristic, difficulty):
        self.difficulty = difficulty
        self.config = DIFFICULTY_LEVELS[difficulty]
        self.heuristic = heuristic if heuristic is not None else Domino_Heuristic()
        self.MinMax = MinMax(
            self.heuristic,
            depth=self.config.get("depth", 3),
            samples=self.config.get("samples", 3),
            time_limit=self.config.get("time", 1.0),
        )
        # Short human readable info line shown by the GUI.
        self.last_report = ""

    def has_available_moves(self, legal_moves):
        return len(legal_moves) > 0

    def make_decision(self, game_engine, player):
        """Return (tile, side) or None when the player has no legal move."""
        legal_moves = game_engine.get_legal_moves(player)
        if not self.has_available_moves(legal_moves):
            return None
        game_state = game_engine.get_ai_game_state()
        return self.choose_move(game_state, legal_moves)

    def choose_move(self, game_state, legal_moves):
        if len(legal_moves) == 1:
            self.last_report = "Only one legal move"
            return legal_moves[0]

        if self.difficulty == "medium":
            tile, side, score = self.heuristic.greedy_Best_First_Search(
                game_state, legal_moves
            )
            self.last_report = f"Greedy best-first (score {score})"
            return tile, side

        if self.difficulty == "hard":
            move = self.MinMax.get_best_move(game_state, legal_moves)
            self.last_report = (
                f"Minimax d={self.config.get('depth', 3)} "
                f"({self.MinMax.nodes} nodes, {self.config.get('samples', 3)} samples)"
            )
            return move

        # Unknown difficulty: safe deterministic fallback.
        self.last_report = ""
        return legal_moves[0]
