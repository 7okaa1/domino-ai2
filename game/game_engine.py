"""Game engine: board, deck/boneyard, players and the rules of one round.

Conventions used across the whole project after integration:
- Tiles are `Domino_Tile` objects everywhere (hands, board, boneyard).
- Side names are "Left" / "Right" (helpers normalise the case, so the GUI
  can pass "left"/"right").
- `get_legal_moves(player)` returns (tile, side) pairs.
- `get_valid_sides(tile)` returns lower-case side names for the GUI.
- Turn order lives in `current_player`; playing a tile or passing switches
  the turn, drawing does not.
- The engine does not manage match scores - Game_Manager does.
"""
from game.board import Domino_Board
from game.domino import Domino_Deck, Domino_Tile


class Game_Engine:
    def __init__(self, players, game_mode, Total_score_of_game=0):
        self.game_mode = game_mode  # 1: Player vs Player, 2: Player vs AI
        self.Total_score_of_game = Total_score_of_game

        self.player_1 = players[0]
        self.player_2 = players[1]

        self._score_player_1 = 0
        self._score_player_2 = 0

        self.board = Domino_Board()
        self.deck = Domino_Deck()

        self.current_player = None
        self.opener = None
        self.round_over = False
        self.winner = None

    # ---------------------------------------------------------- lifecycle
    def start_game(self):
        if not self.board.is_empty():
            print("The Game is Already Started", end="\n")
            return

        # Deal 7 + 7 tiles; the remaining 14 stay in the deck (boneyard).
        while True:
            self.deck.generate()
            self.deck.shuffle()
            self.player_1.hand = self.deck.Tiles[:7]
            self.player_2.hand = self.deck.Tiles[7:14]
            if self.check_initial_distribution():
                break
        self.deck.Tiles = self.deck.Tiles[14:]

        # The owner of the highest double opens; with no double at all,
        # the heaviest tile opens (existing house rule, kept).
        double_1 = self._highest_double(self.player_1)
        double_2 = self._highest_double(self.player_2)
        if double_1 is not None or double_2 is not None:
            if double_1 is not None and (
                double_2 is None or double_1.get_points() > double_2.get_points()
            ):
                opener, opening = self.player_1, double_1
            else:
                opener, opening = self.player_2, double_2
        else:
            best_1 = max(self.player_1.get_hand(), key=lambda t: t.get_points())
            best_2 = max(self.player_2.get_hand(), key=lambda t: t.get_points())
            if best_1.get_points() >= best_2.get_points():
                opener, opening = self.player_1, best_1
            else:
                opener, opening = self.player_2, best_2

        self.board.add_first_tile(opening)
        opener.remove_tile(opening)
        self.opener = opener
        self.current_player = self.other_player(opener)
        self.round_over = False
        self.winner = None

    def _highest_double(self, player):
        doubles = [t for t in player.get_hand() if t.is_double()]
        return max(doubles, key=lambda t: t.get_points()) if doubles else None

    def other_player(self, player):
        return self.player_2 if player is self.player_1 else self.player_1

    def check_initial_distribution(self):
        """Reject deals where one number appears more than 5 times in a hand."""
        for player in (self.player_1, self.player_2):
            suit_count = [0] * 7
            for tile in player.get_hand():
                left, right = tile.get_value()
                suit_count[left] += 1
                if left != right:
                    suit_count[right] += 1
            if max(suit_count) > 5:
                return False
        return True

    # ------------------------------------------------------- moves & turns
    @staticmethod
    def _normalize_side(side):
        side = str(side)
        return side[:1].upper() + side[1:].lower() if side else side

    @staticmethod
    def _tile_values(tile):
        return tile.get_value() if isinstance(tile, Domino_Tile) else tuple(tile)

    def get_legal_moves(self, player):
        """All legal moves for `player` as (tile, side) pairs, side Left/Right."""
        moves = []
        left_value = self.board.get_left_end()
        right_value = self.board.get_right_end()
        for tile in player.get_hand():
            u, v = tile.get_value()
            if left_value is not None and (u == left_value or v == left_value):
                moves.append((tile, "Left"))
            if right_value is not None and (u == right_value or v == right_value):
                moves.append((tile, "Right"))
        return moves

    def get_valid_sides(self, tile):
        """Lower-case side names for the GUI: [], ["left"], ["right"] or both."""
        u, v = self._tile_values(tile)
        sides = []
        left_value = self.board.get_left_end()
        right_value = self.board.get_right_end()
        if left_value is not None and (u == left_value or v == left_value):
            sides.append("left")
        if right_value is not None and (u == right_value or v == right_value):
            sides.append("right")
        return sides

    def is_valid_move(self, tile, side):
        side = self._normalize_side(side)
        u, v = self._tile_values(tile)
        if side == "Center":
            return self.board.is_empty()
        if side == "Left":
            left_value = self.board.get_left_end()
            return left_value is not None and (u == left_value or v == left_value)
        if side == "Right":
            right_value = self.board.get_right_end()
            return right_value is not None and (u == right_value or v == right_value)
        return False

    def make_move(self, player, tile, side):
        """Play `tile` on `side`. Returns False (state untouched) if illegal."""
        side = self._normalize_side(side)
        if not player.has_tile(tile):
            return False
        if not self.is_valid_move(tile, side):
            return False
        if side == "Center":
            if not self.board.is_empty():
                return False
            self.board.add_first_tile(tile)
        elif side == "Left":
            self.board.place_left(tile)
        elif side == "Right":
            self.board.place_right(tile)
        else:
            return False

        player.remove_tile(tile)

        if player.has_empty_hand():
            self.round_over = True
            self.winner = player
        else:
            self.current_player = self.other_player(player)
        return True

    def draw_tile(self, player):
        """Take one tile from the boneyard into `player`'s hand.
        Drawing does not change whose turn it is."""
        tile = self.deck.draw()
        if tile is None:
            print(f"the boneyard is empty ({self.deck.remaining_count()})")
            return None
        player.add_tile(tile)
        return tile

    def can_draw(self, player):
        """True while the boneyard still has tiles."""
        return not self.deck.is_empty()

    def pass_turn(self, player):
        """Pass: only legal with no matching tile and an empty boneyard."""
        if self.get_legal_moves(player):
            return False
        if self.can_draw(player):
            return False
        self.current_player = self.other_player(player)
        return True

    # -------------------------------------------------------- end of round
    def check_blocked_game(self):
        return (
            self.deck.is_empty()
            and not self.get_legal_moves(self.player_1)
            and not self.get_legal_moves(self.player_2)
        )

    def get_winner(self):
        """Pure detection: empty hand wins, else blocked game -> lower points."""
        if self.player_1.has_empty_hand():
            return self.player_1
        if self.player_2.has_empty_hand():
            return self.player_2
        if self.check_blocked_game():
            points_1 = self.player_1.get_total_points()
            points_2 = self.player_2.get_total_points()
            if points_1 < points_2:
                return self.player_1
            if points_2 < points_1:
                return self.player_2
        return None

    def check_winner(self):
        """Kept for backward compatibility: same as get_winner()."""
        return self.get_winner()

    def is_round_over(self):
        """The round is over when someone emptied a hand OR the game is
        blocked. The blocked check also covers the equal-points tie
        (get_winner() -> None): the round then ends as a draw, otherwise
        both players would pass back and forth forever (reported bug)."""
        return (
            self.round_over
            or self.check_winner() is not None
            or self.check_blocked_game()
        )

    def get_current_player(self):
        return self.current_player

    def is_game_over(self):
        """Match-level target score. 0 means single rounds -> never over here.
        Reaching the target (>=) ends the match; the classic target is 151.
        Game_Manager keeps `scores` as the source of truth and syncs
        `_score_player_1/2` here after every scored round."""
        if self.Total_score_of_game <= 0:
            return False
        return (
            self._score_player_1 >= self.Total_score_of_game
            or self._score_player_2 >= self.Total_score_of_game
        )

    # ----------------------------------------------------------- game state
    def get_game_state(self):
        """Full state - only for Player vs Player or debugging."""
        winner = self.get_winner()
        return {
            "board": self.board.get_tiles(),
            "left_end": self.board.get_left_end(),
            "right_end": self.board.get_right_end(),
            "player_1_hand": self.player_1.get_hand(),
            "player_2_hand": self.player_2.get_hand(),
            "current_player": self.current_player.name if self.current_player else None,
            "game_over": self.is_round_over(),
            "winner": winner.name if winner else None,
        }

    def get_ai_game_state(self):
        """What the AI is allowed to see: its own hand + public information.
        The opponent's tiles are never included (imperfect information)."""
        winner = self.get_winner()
        return {
            "board": self.board.get_tiles(),
            "left_end": self.board.get_left_end(),
            "right_end": self.board.get_right_end(),
            "ai_hand": self.player_2.get_hand(),
            "opponent_hand_size": self.player_1.get_hand_size(),
            "boneyard_size": self.deck.remaining_count(),
            "legal_moves": self.get_legal_moves(self.player_2),
            "current_player": "AI",
            "game_over": self.is_round_over(),
            "winner": winner.name if winner else None,
        }
