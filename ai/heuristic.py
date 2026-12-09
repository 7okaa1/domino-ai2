"""Heuristic evaluation for the Domino AI.

The AI only ever receives public information plus its own hand (the state
is built by Game_Engine.get_ai_game_state()):
    game_state = {"ai_hand": [...], "left_end": int, "right_end": int, ...}

1. Greedy Best-First Search (Medium):
   generate all legal moves, evaluate each with the heuristic, take the best.
2. MinMax + Alpha-Beta (Hard) uses `calculate_move_availability` and the
   same state format (see MinMax.py).
"""
from math import floor


def _values(tile):
    """(left, right) numbers of a tile - accepts Domino_Tile or tuple."""
    if hasattr(tile, "get_value"):
        return tile.get_value()
    return tuple(tile)


class Domino_Heuristic:
    def __init__(self, Ai_player=None):
        # Optional reference to the AI player; not required for evaluation.
        self.player = Ai_player

    # ------------------------------------------------- open ends after move
    def evaluate_open_ends(self, game_state, move):
        tile, side = move
        left_end_value = game_state["left_end"]
        right_end_value = game_state["right_end"]

        u, v = _values(tile)

        if side == "Left":
            left_end_value = v if u == left_end_value else u
        elif side == "Right":
            right_end_value = v if u == right_end_value else u

        return left_end_value, right_end_value

    def calculate_move_availability(self, hand, left_end, right_end):
        """How many tiles of `hand` fit on each open end."""
        left_moves = 0
        right_moves = 0

        for tile in hand:
            u, v = _values(tile)
            if u == left_end or v == left_end:
                left_moves += 1
            if u == right_end or v == right_end:
                right_moves += 1

        return left_moves, right_moves

    # ------------------------------------------------------- move scoring
    def evaluate_move(self, game_state, move):
        """Score of playing `move` = (tile, side) from the AI's hand."""
        tile, side = move

        left_end, right_end = self.evaluate_open_ends(game_state, move)

        remaining_hand = list(game_state["ai_hand"])
        for i, t in enumerate(remaining_hand):
            if t == tile:
                del remaining_hand[i]
                break

        score = self.evaluate_remaining_hand_in_next_turn(
            remaining_hand, left_end, right_end
        )
        score += self.evaluate_double(tile)
        return score

    def evaluate_double(self, tile):
        """Doubles are good to get rid of (they only match one number)."""
        u, v = _values(tile)
        if u == v:
            return 4
        return 0

    def evaluate_remaining_hand_in_next_turn(self, hand, left_end, right_end):
        """Estimated availability of the remaining hand on the next turn."""
        edges_for_left_side = []
        edges_for_right_side = []

        for tile in hand:
            u, v = _values(tile)
            if u == left_end or v == left_end:
                edges_for_left_side.append((u, v) if u == left_end else (v, u))
            if u == right_end or v == right_end:
                edges_for_right_side.append((u, v) if u == right_end else (v, u))

        probability = floor(
            0.5 * max(len(edges_for_left_side), len(edges_for_right_side))
        )
        return probability

    def get_best_tile(self, total_list_probabilities):
        tile = (-1, -1)
        side = ""
        max_probability = -1

        for cur_tile, cur_side, cur_probability in total_list_probabilities:
            if cur_probability > max_probability:
                tile, side, max_probability = cur_tile, cur_side, cur_probability

        return tile, side, max_probability

    # ------------------------------------------------- Greedy Best-First
    def greedy_Best_First_Search(self, game_state, legal_moves):
        """Evaluate every legal (tile, side) move and return the best one."""
        total_list_probabilities = []

        for tile, side in legal_moves:
            probability = self.evaluate_move(game_state, (tile, side))
            total_list_probabilities.append((tile, side, probability))

        return self.get_best_tile(total_list_probabilities)
