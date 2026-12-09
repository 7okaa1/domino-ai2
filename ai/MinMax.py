"""Minimax with Alpha-Beta pruning for the Domino AI (Hard difficulty).

Imperfect information: the opponent's real hand is never read. The search
models the unknown hand by sampling plausible hands from the tiles the AI
cannot see (opponent hand + boneyard) and averages the scores over the
samples. Legal public facts (own hand, board, open ends, opponent hand
size, boneyard size) come from Game_Engine.get_ai_game_state().

Simulation states use plain dicts:
    {"board", "left_end", "right_end", "ai_hand", "opp_hand",
     "current_player": "AI"|"OPP", "game_over", "winner"}
"""
import random
import time

from game.domino import Domino_Tile

WIN_SCORE = 10000


class MinMax:
    def __init__(self, heuristic, depth=3, samples=3, time_limit=1.0):
        self.heuristic = heuristic
        self.depth = depth
        self.samples = samples
        self.time_limit = time_limit
        self.nodes = 0

    # ------------------------------------------------------------------ api
    def get_best_move(self, game_state, legal_moves=None):
        """Return the best (tile, side) move, or None when there is none."""
        if legal_moves is None:
            legal_moves = list(game_state.get("legal_moves", []))
        if not legal_moves:
            return None
        if len(legal_moves) == 1:
            return legal_moves[0]

        self.nodes = 0
        unseen = self.unseen_tiles(game_state)
        opponent_size = min(game_state.get("opponent_hand_size", 0), len(unseen))

        # (move, accumulated score, samples used)
        totals = [[move, 0.0, 0] for move in legal_moves]
        start = time.time()

        for _ in range(self.samples):
            if time.time() - start > self.time_limit:
                break
            opp_hand = random.sample(unseen, opponent_size) if opponent_size else []
            state = self._root_state(game_state, opp_hand)
            for entry in totals:
                next_state = self.simulate_move(state, entry[0])
                entry[1] += self.alpha_beta_pruning(next_state, self.depth - 1)
                entry[2] += 1

        best_move, best_score = None, float("-inf")
        for move, score, used in totals:
            if used == 0:
                continue
            average = score / used
            if average > best_score:
                best_move, best_score = move, average

        if best_move is None:  # time budget exhausted before any sample
            best_move = legal_moves[0]
        return best_move

    # ------------------------------------------------------------ modelling
    def unseen_tiles(self, game_state):
        """Tiles the AI cannot see: everything not on the board and not
        in its own hand (i.e. opponent hand + boneyard)."""
        seen = list(game_state.get("board", [])) + list(game_state.get("ai_hand", []))
        unseen = []
        for left in range(7):
            for right in range(left, 7):
                tile = Domino_Tile(left, right)
                if not any(t == tile for t in seen):
                    unseen.append(tile)
        return unseen

    def _root_state(self, game_state, opp_hand):
        return {
            "board": list(game_state.get("board", [])),
            "left_end": game_state["left_end"],
            "right_end": game_state["right_end"],
            "ai_hand": list(game_state["ai_hand"]),
            "opp_hand": list(opp_hand),
            "current_player": "AI",
            "game_over": False,
            "winner": None,
        }

    def simulate_move(self, game_state, move):
        """Apply `move` on a copied state; the original is never modified."""
        tile, side = move[0], move[1]

        new_state = dict(game_state)
        new_state["board"] = list(game_state["board"])
        new_state["ai_hand"] = list(game_state["ai_hand"])
        new_state["opp_hand"] = list(game_state["opp_hand"])

        current_player = game_state["current_player"]
        hand = new_state["ai_hand"] if current_player == "AI" else new_state["opp_hand"]

        u, v = tile.get_value()
        left_end = game_state["left_end"]
        right_end = game_state["right_end"]

        if side == "Left":
            new_state["left_end"] = v if u == left_end else u
        elif side == "Right":
            new_state["right_end"] = v if u == right_end else u

        for i, t in enumerate(hand):
            if t == tile:
                del hand[i]
                break

        if len(hand) == 0:
            new_state["game_over"] = True
            new_state["winner"] = current_player

        new_state["current_player"] = "OPP" if current_player == "AI" else "AI"
        return new_state

    def _legal_moves(self, hand, left_end, right_end):
        moves = []
        for tile in hand:
            u, v = tile.get_value()
            if left_end is not None and (u == left_end or v == left_end):
                moves.append((tile, "Left"))
            if right_end is not None and (u == right_end or v == right_end):
                moves.append((tile, "Right"))
        return moves

    # -------------------------------------------------------------- search
    def alpha_beta_pruning(self, game_state, depth, alpha=float("-inf"), beta=float("inf")):
        self.nodes += 1

        if game_state["game_over"]:
            if game_state["winner"] == "AI":
                return WIN_SCORE
            if game_state["winner"] == "OPP":
                return -WIN_SCORE
            return 0
        if depth == 0:
            return self.evaluate_state(game_state)

        current = game_state["current_player"]
        hand = game_state["ai_hand"] if current == "AI" else game_state["opp_hand"]
        moves = self._legal_moves(hand, game_state["left_end"], game_state["right_end"])

        if not moves:
            # Simulated player cannot move and cannot draw: pass.
            nxt = dict(game_state)
            nxt["current_player"] = "OPP" if current == "AI" else "AI"
            return self.alpha_beta_pruning(nxt, depth - 1, alpha, beta)

        if current == "AI":
            value = float("-inf")
            for move in moves:
                score = self.alpha_beta_pruning(
                    self.simulate_move(game_state, move), depth - 1, alpha, beta
                )
                value = max(value, score)
                alpha = max(alpha, value)
                if beta <= alpha:
                    break
            return value

        value = float("inf")
        for move in moves:
            score = self.alpha_beta_pruning(
                self.simulate_move(game_state, move), depth - 1, alpha, beta
            )
            value = min(value, score)
            beta = min(beta, value)
            if beta <= alpha:
                break
        return value

    def minimax(self, game_state, depth, alpha=float("-inf"), beta=float("inf"), maximizing=True):
        """Classic minimax entry kept for API compatibility (pruned inside)."""
        return self.alpha_beta_pruning(game_state, depth, alpha, beta)

    # ---------------------------------------------------------- evaluation
    def evaluate_state(self, game_state):
        """Heuristic value of a simulated state from the AI's point of view."""
        if game_state.get("game_over"):
            if game_state.get("winner") == "AI":
                return WIN_SCORE
            if game_state.get("winner") == "OPP":
                return -WIN_SCORE
            return 0

        ai_hand = game_state["ai_hand"]
        opponent_size = len(game_state["opp_hand"])

        ai_points = 0
        for tile in ai_hand:
            ai_points += tile.get_points()

        ai_left_moves, ai_right_moves = self.heuristic.calculate_move_availability(
            ai_hand, game_state["left_end"], game_state["right_end"]
        )
        ai_mobility = max(ai_left_moves, ai_right_moves)

        score = 0
        score += (opponent_size - len(ai_hand)) * 5  # hand-size advantage
        score -= ai_points * 2                       # shed heavy tiles
        score += ai_mobility * 3                     # keep flexible
        return score
