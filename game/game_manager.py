"""Game manager: the facade between the GUI, the game engine and the AI agent.

The GUI talks only to this class:
    Game_Manager(game_mode="pve"|"pvp", difficulty="medium"|"hard",
                 target_score=151)
    .start() / .new_round() / .new_match() / .get_current_player()
    .is_human_turn() / .is_game_over() / .is_match_over()
    .ai_think() / .apply_action(action)
    .players / .engine / .agent / .scores / .round_result / .last_action

Actions are ("play", tile, side) | ("draw",) | ("pass",).
The match score is kept here in `self.scores` (keyed by player name).
A match is played to `target_score` points (classic: 151, or a value
chosen at game start: 80 / 120 / 150 / 180): rounds repeat until one
player's cumulative score reaches the target.
"""
from ai.agent import Domino_AI
from ai.heuristic import Domino_Heuristic
from game.game_engine import Game_Engine
from game.player import Player


class Game_Manager:
    # Classic dominoes is traditionally played to 151 points; shorter
    # targets (80 / 120 / 150) or longer ones (180) can be chosen in the menu.
    CLASSIC_TARGET = 151

    def __init__(self, game_mode="pve", difficulty="medium", target_score=None):
        self.game_mode = game_mode  # "pve" or "pvp"
        self.difficulty = difficulty
        self.target_score = int(target_score) if target_score else self.CLASSIC_TARGET
        self.players = []
        self.scores = {}
        self.engine = None
        self.agent = None
        self.round_result = None  # {"winner": Player|None, "reason", "points"}
        self.last_action = (None, None, None, None)

    # ------------------------------------------------------------- setup
    def create_players(self):
        if self.game_mode == "pve":
            self.players = [Player("Player 1", "human"), Player("AI", "ai")]
        else:
            self.players = [Player("Player 1", "human"), Player("Player 2", "human")]
        self.scores = {player.name: 0 for player in self.players}

    def initialize_game(self):
        if not self.players:
            self.create_players()
        if self.game_mode == "pve" and self.agent is None:
            self.agent = Domino_AI(Domino_Heuristic(), self.difficulty)

    def start(self):
        self.new_round()

    def new_round(self):
        """Deal a fresh round, keeping players and match scores."""
        self.initialize_game()
        engine_mode = 2 if self.game_mode == "pve" else 1
        self.engine = Game_Engine(self.players, engine_mode,
                                   Total_score_of_game=self.target_score)
        self.engine.start_game()
        self.round_result = None
        starter = self.engine.opener
        self.last_action = (starter, "play", None, starter)
        self._sync_match_state()

    def new_match(self):
        """Start a brand new match: reset the scores, then deal a fresh round."""
        self.scores = {player.name: 0 for player in self.players}
        self.new_round()

    def _sync_match_state(self):
        """Mirror the match score into the engine so its own
        is_game_over() (Total_score_of_game) agrees with the manager."""
        if self.engine is None:
            return
        self.engine.Total_score_of_game = self.target_score
        self.engine._score_player_1 = self.scores.get(self.engine.player_1.name, 0)
        self.engine._score_player_2 = self.scores.get(self.engine.player_2.name, 0)

    # -------------------------------------------------------------- turns
    def get_current_player(self):
        return self.engine.get_current_player()

    def next_turn(self, player_1_condition=None, player_2_condition=None):
        """Compatibility helper: hand the turn to the other player."""
        current = self.get_current_player()
        self.engine.current_player = self.engine.other_player(current)

    def is_human_turn(self):
        return self.engine is not None and not self.get_current_player().is_ai()

    def is_ai_turn(self):
        return self.engine is not None and self.get_current_player().is_ai()

    def handle_turn(self):
        return self.get_current_player()

    def is_game_over(self):
        """True once the current round is finished (result available)."""
        return self.round_result is not None

    def is_match_over(self):
        """True once a player's cumulative score reached the target score."""
        return any(score >= self.target_score for score in self.scores.values())

    def get_match_winner(self):
        """Player with the highest total once the match is over, else None."""
        if not self.is_match_over() or not self.players:
            return None
        best = max(self.scores, key=self.scores.get)
        return next((p for p in self.players if p.name == best), None)

    def get_winner(self):
        """Winner of the last finished round (None while it is still running)."""
        return self.round_result["winner"] if self.round_result else None

    # -------------------------------------------------------------- AI
    def ai_think(self):
        """Ask the agent for its next action ("play"/"draw"/"pass")."""
        player = self.get_current_player()
        move = self.agent.make_decision(self.engine, player)
        if move is not None:
            return ("play", move[0], move[1])
        if self.engine.can_draw(player):
            return ("draw",)
        return ("pass",)

    # -------------------------------------------------------------- actions
    def apply_action(self, action):
        kind = action[0]
        player = self.get_current_player()

        if kind == "play":
            tile, side = action[1], action[2]
            if not self.engine.make_move(player, tile, side):
                raise ValueError(f"Invalid move rejected: {tile} on {side}")
            self.last_action = (player, "play", tile, player)

        elif kind == "draw":
            # Drawing is only allowed when the player has no legal move.
            if self.engine.get_legal_moves(player):
                raise ValueError("Drawing is only allowed with no legal move")
            if not self.engine.can_draw(player):
                raise ValueError("The boneyard is empty")
            self.engine.draw_tile(player)
            self.last_action = (player, "draw", None, player)

        elif kind == "pass":
            if not self.engine.pass_turn(player):
                raise ValueError("Passing requires no legal move and an empty boneyard")
            self.last_action = (player, "pass", None, player)

        else:
            raise ValueError(f"Unknown action: {kind}")

        self._check_round_end()

    def _check_round_end(self):
        """Detect the end of the round, update scores and build round_result."""
        if self.round_result is not None or not self.engine.is_round_over():
            return

        winner = self.engine.get_winner()
        reason, points = "blocked", 0
        if winner is not None:
            if winner.has_empty_hand():
                reason = "domino"
            loser = self.engine.other_player(winner)
            points = loser.get_total_points()
            self.scores[winner.name] = self.scores.get(winner.name, 0) + points
        else:
            reason = "draw"  # blocked game with equal points

        self.engine.round_over = True
        self.engine.winner = winner
        self.round_result = {"winner": winner, "reason": reason, "points": points}
        self._sync_match_state()
