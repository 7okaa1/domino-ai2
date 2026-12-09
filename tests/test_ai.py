"""AI layer tests: agent, heuristic, MinMax, imperfect-information constraint."""
import random
import unittest

from ai.agent import DIFFICULTY_LEVELS, Domino_AI
from ai.heuristic import Domino_Heuristic
from ai.MinMax import MinMax
from game.domino import Domino_Tile
from game.game_engine import Game_Engine
from game.player import Player


def make_pve_engine():
    human = Player("Player 1", "human")
    ai = Player("AI", "ai")
    engine = Game_Engine([human, ai], 2)
    engine.start_game()
    return engine, human, ai


def fixed_engine():
    """Deterministic position: board (5|5), AI holds matching and dead tiles."""
    human = Player("Player 1", "human")
    ai = Player("AI", "ai")
    engine = Game_Engine([human, ai], 2)
    engine.board.clear()
    engine.board.add_first_tile(Domino_Tile(5, 5))
    ai.hand = [Domino_Tile(5, 3), Domino_Tile(6, 5), Domino_Tile(2, 1), Domino_Tile(0, 0)]
    human.hand = [Domino_Tile(5, 4), Domino_Tile(3, 2), Domino_Tile(6, 6)]
    engine.current_player = ai
    engine.round_over = False
    engine.winner = None
    return engine, human, ai


class Test_AI_Init(unittest.TestCase):
    def test_difficulties_exist(self):
        self.assertIn("medium", DIFFICULTY_LEVELS)
        self.assertIn("hard", DIFFICULTY_LEVELS)

    def test_ai_initialization(self):
        for difficulty in ("medium", "hard"):
            agent = Domino_AI(Domino_Heuristic(), difficulty)
            self.assertEqual(agent.difficulty, difficulty)
            self.assertEqual(agent.config, DIFFICULTY_LEVELS[difficulty])
            self.assertIsInstance(agent.heuristic, Domino_Heuristic)
            self.assertIsInstance(agent.MinMax, MinMax)
            self.assertEqual(agent.last_report, "")


class Test_AI_Decision(unittest.TestCase):
    def test_ai_has_legal_moves(self):
        agent = Domino_AI(Domino_Heuristic(), "medium")
        self.assertTrue(agent.has_available_moves([(Domino_Tile(5, 5), "Left")]))
        self.assertFalse(agent.has_available_moves([]))

    def test_ai_choose_move_medium(self):
        engine, human, ai = fixed_engine()
        random.seed(42)
        agent = Domino_AI(Domino_Heuristic(), "medium")
        legal = engine.get_legal_moves(ai)
        self.assertEqual(len(legal), 4)  # (5|3) and (6|5), each on both sides

        move = agent.make_decision(engine, ai)
        self.assertIsNotNone(move)
        self.assertIn(move, legal)
        self.assertTrue(engine.player_2.has_tile(move[0]))

    def test_ai_returns_valid_move_hard(self):
        engine, human, ai = fixed_engine()
        for seed in (0, 1, 2):
            random.seed(seed)
            agent = Domino_AI(Domino_Heuristic(), "hard")
            legal = engine.get_legal_moves(ai)
            move = agent.make_decision(engine, ai)
            self.assertIsNotNone(move)
            self.assertIn(move, legal)

    def test_ai_no_moves(self):
        human = Player("Player 1", "human")
        ai = Player("AI", "ai")
        engine = Game_Engine([human, ai], 2)
        engine.board.clear()
        engine.board.add_first_tile(Domino_Tile(5, 5))
        ai.hand = [Domino_Tile(6, 4), Domino_Tile(3, 2), Domino_Tile(1, 0)]
        human.hand = [Domino_Tile(5, 4)]
        engine.current_player = ai
        engine.round_over = False
        engine.winner = None

        self.assertEqual(engine.get_legal_moves(ai), [])
        for difficulty in ("medium", "hard"):
            agent = Domino_AI(Domino_Heuristic(), difficulty)
            self.assertIsNone(agent.make_decision(engine, ai))


class Test_Heuristic(unittest.TestCase):
    def test_ai_heuristic_score(self):
        heuristic = Domino_Heuristic()

        # Playing (5|3) on the left: remaining (6|2) fits nowhere -> 0
        state = {"ai_hand": [Domino_Tile(5, 3), Domino_Tile(6, 2)],
                 "left_end": 5, "right_end": 5}
        self.assertEqual(heuristic.evaluate_move(state, (Domino_Tile(5, 3), "Left")), 0)

        # Playing the double (5|5) earns the +4 double bonus
        state = {"ai_hand": [Domino_Tile(5, 5), Domino_Tile(6, 2)],
                 "left_end": 5, "right_end": 5}
        self.assertEqual(heuristic.evaluate_move(state, (Domino_Tile(5, 5), "Left")), 4)

    def test_evaluate_double(self):
        heuristic = Domino_Heuristic()
        self.assertEqual(heuristic.evaluate_double(Domino_Tile(4, 4)), 4)
        self.assertEqual(heuristic.evaluate_double(Domino_Tile(4, 1)), 0)

    def test_calculate_move_availability(self):
        heuristic = Domino_Heuristic()
        hand = [Domino_Tile(5, 3), Domino_Tile(6, 5), Domino_Tile(2, 1)]
        self.assertEqual(heuristic.calculate_move_availability(hand, 5, 2), (2, 1))

    def test_greedy_prefers_double(self):
        heuristic = Domino_Heuristic()
        state = {"ai_hand": [Domino_Tile(5, 5), Domino_Tile(5, 3)],
                 "left_end": 5, "right_end": 6}
        moves = [(Domino_Tile(5, 5), "Left"), (Domino_Tile(5, 3), "Left")]
        tile, side, score = heuristic.greedy_Best_First_Search(state, moves)
        self.assertEqual(tile, Domino_Tile(5, 5))
        self.assertEqual(score, 4)


class Test_MinMax(unittest.TestCase):
    def _root_state(self):
        return {
            "board": [],
            "left_end": 5,
            "right_end": 5,
            "ai_hand": [Domino_Tile(5, 3)],
            "opp_hand": [Domino_Tile(6, 4), Domino_Tile(2, 1)],
            "current_player": "AI",
            "game_over": False,
            "winner": None,
        }

    def test_minimax_prefers_immediate_win(self):
        random.seed(0)
        mm = MinMax(Domino_Heuristic(), depth=3, samples=1)
        state = self._root_state()
        legal = [(Domino_Tile(5, 3), "Left"), (Domino_Tile(5, 3), "Right")]
        move = mm.get_best_move(state, legal)
        self.assertIsNotNone(move)
        self.assertEqual(move[0], Domino_Tile(5, 3))

    def test_terminal_state_evaluation(self):
        mm = MinMax(Domino_Heuristic())
        state = self._root_state()
        nxt = mm.simulate_move(state, (Domino_Tile(5, 3), "Left"))
        self.assertTrue(nxt["game_over"])
        self.assertEqual(nxt["winner"], "AI")
        self.assertEqual(mm.alpha_beta_pruning(nxt, 2), 10000)

        losing = dict(state, current_player="OPP", ai_hand=[Domino_Tile(2, 1)],
                      opp_hand=[Domino_Tile(5, 0)], game_over=False, winner=None)
        nxt2 = mm.simulate_move(losing, (Domino_Tile(5, 0), "Right"))
        self.assertEqual(nxt2["winner"], "OPP")
        self.assertEqual(mm.alpha_beta_pruning(nxt2, 2), -10000)

    def test_simulation_does_not_mutate_state(self):
        engine, human, ai = make_pve_engine()
        random.seed(7)
        agent = Domino_AI(Domino_Heuristic(), "hard")

        board_before = engine.board.get_board_size()
        hand_before = ai.get_hand_size()
        state = engine.get_ai_game_state()
        snapshot = (
            [t.get_value() for t in state["board"]],
            [t.get_value() for t in state["ai_hand"]],
            state["left_end"],
            state["right_end"],
            state["opponent_hand_size"],
        )

        agent.make_decision(engine, ai)

        state_after = engine.get_ai_game_state()
        snapshot_after = (
            [t.get_value() for t in state_after["board"]],
            [t.get_value() for t in state_after["ai_hand"]],
            state_after["left_end"],
            state_after["right_end"],
            state_after["opponent_hand_size"],
        )
        self.assertEqual(snapshot, snapshot_after)
        self.assertEqual(engine.board.get_board_size(), board_before)
        self.assertEqual(ai.get_hand_size(), hand_before)

    def test_simulate_move_copies(self):
        mm = MinMax(Domino_Heuristic())
        state = self._root_state()
        nxt = mm.simulate_move(state, (Domino_Tile(5, 3), "Left"))
        self.assertEqual(len(state["ai_hand"]), 1)          # original untouched
        self.assertEqual(len(nxt["ai_hand"]), 0)
        self.assertEqual(state["left_end"], 5)
        self.assertEqual(nxt["left_end"], 3)
        self.assertEqual(nxt["current_player"], "OPP")

    def test_alpha_beta_pruning_returns_legal_move(self):
        random.seed(11)
        engine, human, ai = fixed_engine()
        agent = Domino_AI(Domino_Heuristic(), "hard")
        legal = engine.get_legal_moves(ai)
        move = agent.make_decision(engine, ai)
        self.assertIn(move, legal)
        self.assertGreater(agent.MinMax.nodes, 0)


class Test_Imperfect_Information(unittest.TestCase):
    """The AI must never see the opponent's hidden hand."""

    def test_ai_state_has_no_opponent_tiles(self):
        engine, human, ai = make_pve_engine()
        state = engine.get_ai_game_state()

        expected_keys = {
            "board", "left_end", "right_end", "ai_hand",
            "opponent_hand_size", "boneyard_size", "legal_moves",
            "current_player", "game_over", "winner",
        }
        self.assertEqual(set(state.keys()), expected_keys)
        self.assertIsInstance(state["opponent_hand_size"], int)
        # ai_hand is the AI's own hand
        self.assertEqual(
            sorted(t.get_value() for t in state["ai_hand"]),
            sorted(t.get_value() for t in ai.get_hand()),
        )

    def test_unseen_tiles_exclude_known_tiles(self):
        engine, human, ai = make_pve_engine()
        state = engine.get_ai_game_state()
        mm = MinMax(Domino_Heuristic())
        unseen = mm.unseen_tiles(state)
        expected = 28 - len(state["board"]) - len(state["ai_hand"])
        self.assertEqual(len(unseen), expected)
        for tile in unseen:
            self.assertNotIn(tile, state["board"])
            self.assertNotIn(tile, state["ai_hand"])


if __name__ == "__main__":
    unittest.main()
