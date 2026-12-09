"""GUI + full-integration tests.

The sandbox has no physical display, so pygame runs with the SDL dummy
video driver: every screen is really rendered into an off-screen surface
and every rule is checked through the real Game_Manager / Game_Screen
objects (not mocks).
"""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import random
import unittest

import pygame

from game.game_manager import Game_Manager
from gui.game_screen import Game_Screen
from gui.menu import Main_Menu
from gui.theme import HEIGHT, WIDTH


def _click_event(rect):
    return pygame.event.Event(
        pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": rect.center}
    )


def _key_event(key):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


class Test_GUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((WIDTH, HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    # ------------------------------------------------------------ menu
    def test_menu_navigation(self):
        menu = Main_Menu(self.screen)
        menu.draw()
        self.assertEqual(menu.state, "splash")
        self.assertIsNone(menu.get_selected_mode())

        menu.handle_events(_click_event(menu.buttons["splash"][0].rect))
        self.assertEqual(menu.state, "main")

        menu.handle_events(_click_event(menu.buttons["main"][2].rect))   # rules
        self.assertEqual(menu.state, "rules")
        menu.handle_events(_click_event(menu.buttons["rules"][0].rect))  # back
        self.assertEqual(menu.state, "main")

        # pvp: mode -> target score screen -> game
        menu.handle_events(_click_event(menu.buttons["main"][1].rect))   # pvp
        self.assertEqual(menu.state, "target")
        self.assertIsNone(menu.get_selected_mode())
        menu.handle_events(_click_event(menu.buttons["target"][3].rect))  # 151 classic
        self.assertEqual(menu.get_selected_mode(),
                         {"mode": "pvp", "difficulty": None, "target_score": 151})

        menu.reset()
        self.assertIsNone(menu.get_selected_mode())
        self.assertEqual(menu.state, "main")

        # pve: mode -> difficulty -> target score screen -> game
        menu.handle_events(_click_event(menu.buttons["main"][0].rect))  # pve
        self.assertEqual(menu.state, "difficulty")
        menu.draw()
        menu.handle_events(_click_event(menu.buttons["difficulty"][1].rect))  # hard
        self.assertEqual(menu.state, "target")
        self.assertIsNone(menu.get_selected_mode())
        menu.handle_events(_click_event(menu.buttons["target"][0].rect))      # 80
        self.assertEqual(menu.get_selected_mode(),
                         {"mode": "pve", "difficulty": "hard", "target_score": 80})

        # back from the target screen returns to difficulty (pve flow)
        menu.reset()
        menu.handle_events(_click_event(menu.buttons["main"][0].rect))
        menu.handle_events(_click_event(menu.buttons["difficulty"][0].rect))  # medium
        self.assertEqual(menu.state, "target")
        menu.handle_events(_click_event(menu.buttons["target"][-1].rect))     # back
        self.assertEqual(menu.state, "difficulty")

    # ------------------------------------------------- game screens render
    def test_game_screen_pvp_renders(self):
        manager = Game_Manager("pvp")
        game = Game_Screen(self.screen, manager)
        for _ in range(5):
            game.update()
            game.draw()
        self.assertFalse(game.exit_to_menu)
        self.assertTrue(game.handover)          # hot-seat: hide tiles at start

        game.handle_events(_click_event(game.ready_btn.rect))   # "I'm ready"
        self.assertFalse(game.handover)
        game.update()
        game.draw()

        game.handle_events(_key_event(pygame.K_ESCAPE))          # back to menu
        self.assertTrue(game.exit_to_menu)

    def test_game_screen_pve_smoke(self):
        manager = Game_Manager("pve", "hard")
        game = Game_Screen(self.screen, manager)
        game.update()
        game.draw()
        self.assertFalse(game.exit_to_menu)
        self.assertEqual(game.gm.engine.board.get_board_size(), 1)

    # ------------------------------------------ full rounds through manager
    @staticmethod
    def _auto_action(manager, player):
        """A legal action for `player` (AI decision or first legal move)."""
        if player.is_ai():
            return manager.ai_think()
        legal = manager.engine.get_legal_moves(player)
        if legal:
            return ("play", legal[0][0], legal[0][1])
        if manager.engine.can_draw(player):
            return ("draw",)
        return ("pass",)

    def _play_full_round(self, mode, difficulty="medium"):
        manager = Game_Manager(mode, difficulty)
        manager.start()

        guard = 0
        while not manager.is_game_over():
            manager.apply_action(self._auto_action(manager, manager.get_current_player()))
            guard += 1
            self.assertLess(guard, 600, "the round did not terminate")

        result = manager.round_result
        self.assertIn(result["reason"], ("domino", "blocked", "draw"))
        if result["winner"] is not None:
            self.assertGreaterEqual(result["points"], 0)

        # Tile conservation and no duplicates
        everything = (
            manager.players[0].get_hand()
            + manager.players[1].get_hand()
            + manager.engine.board.get_tiles()
            + list(manager.engine.deck.Tiles)
        )
        values = sorted(tuple(sorted(t.get_value())) for t in everything)
        self.assertEqual(len(values), 28)
        self.assertEqual(len(set(values)), 28)

        # Scores only grow and the winner got the points
        winner = result["winner"]
        if winner is not None:
            self.assertEqual(manager.scores[winner.name], result["points"])
        return manager

    def test_full_round_pvp(self):
        for seed in range(3):
            random.seed(seed)
            self._play_full_round("pvp")

    def test_full_round_pve_medium(self):
        for seed in range(3):
            random.seed(seed)
            manager = self._play_full_round("pve", "medium")
            self.assertIsNotNone(manager.agent)

    def test_full_round_pve_hard(self):
        for seed in range(2):
            random.seed(seed)
            self._play_full_round("pve", "hard")

    # --------------------------------------------- match played to a target
    def test_full_match_to_target(self):
        """Rounds repeat until a player reaches the target total score."""
        random.seed(11)
        manager = Game_Manager("pve", "medium", target_score=15)
        manager.start()
        self.assertEqual(manager.target_score, 15)
        self.assertFalse(manager.is_match_over())

        rounds = 0
        while not manager.is_match_over():
            guard = 0
            while not manager.is_game_over():
                manager.apply_action(
                    self._auto_action(manager, manager.get_current_player()))
                guard += 1
                self.assertLess(guard, 600, "the round did not terminate")
            rounds += 1
            self.assertLess(rounds, 60, "the match did not terminate")
            if not manager.is_match_over():
                manager.new_round()

        champion = manager.get_match_winner()
        self.assertIsNotNone(champion)
        self.assertGreaterEqual(manager.scores[champion.name], manager.target_score)
        self.assertTrue(all(score < manager.target_score
                            for name, score in manager.scores.items()
                            if name != champion.name))
        # the engine mirrors the match state (Total_score_of_game)
        self.assertTrue(manager.engine.is_game_over())
        self.assertEqual(manager.engine.Total_score_of_game, 15)

        # a fresh match resets the scores and deals a new round
        manager.new_match()
        self.assertTrue(all(score == 0 for score in manager.scores.values()))
        self.assertFalse(manager.is_match_over())
        self.assertFalse(manager.engine.is_game_over())
        self.assertEqual(manager.engine.board.get_board_size(), 1)

    def test_default_target_is_classic_151(self):
        for kwargs in ({}, {"target_score": None}, {"target_score": 0}):
            manager = Game_Manager("pvp", **kwargs)
            self.assertEqual(manager.target_score, 151)
        self.assertEqual(Game_Manager("pve", "hard", target_score=80).target_score, 80)

    def test_blocked_tie_round_ends_in_draw(self):
        """Reported bug: blocked game with equal points, empty boneyard ->
        the round must end as a draw, not pass back and forth forever."""
        random.seed(0)
        manager = Game_Manager("pvp")
        manager.start()
        engine, p1, p2 = manager.engine, manager.players[0], manager.players[1]

        # empty the boneyard, then keep one unplayable tile per player
        # with the same pip total (both stuck, nobody can score)
        while not engine.deck.is_empty():
            engine.draw_tile(p1)
        left, right = engine.board.get_left_end(), engine.board.get_right_end()
        p1_unplayable = [t for t in p1.hand if not t.matches(left) and not t.matches(right)]
        p2_unplayable = [t for t in p2.hand if not t.matches(left) and not t.matches(right)]
        pair = next(((a, b) for a in p1_unplayable for b in p2_unplayable
                      if a.get_points() == b.get_points()), None)
        self.assertIsNotNone(pair, "no equal-points blocked deal found")
        a, b = pair
        p1.hand, p2.hand = [a], [b]
        scores_before = dict(manager.scores)

        # the next pass concludes the round as a drawn round
        manager.apply_action(("pass",))
        self.assertTrue(manager.is_game_over())
        result = manager.round_result
        self.assertIsNone(result["winner"])
        self.assertEqual(result["reason"], "draw")
        self.assertEqual(result["points"], 0)
        self.assertEqual(manager.scores, scores_before)   # nobody scores

        # the match can continue with a fresh round
        manager.new_round()
        self.assertFalse(manager.is_game_over())
        self.assertEqual(manager.engine.board.get_board_size(), 1)

    def test_round_rules(self):
        random.seed(5)
        manager = Game_Manager("pvp")
        manager.start()
        engine = manager.engine

        # A tile can only be played on a matching end
        player = manager.get_current_player()
        legal = engine.get_legal_moves(player)
        self.assertTrue(legal)
        tile, side = legal[0]
        end = (
            engine.board.get_left_end() if side == "Left"
            else engine.board.get_right_end()
        )
        self.assertIn(end, tile.get_value())

        # Drawing is rejected while a legal move exists
        with self.assertRaises(ValueError):
            manager.apply_action(("draw",))

        # A move that does not fit is rejected without state change
        for hand_tile in player.get_hand():
            if hand_tile not in [m[0] for m in legal]:
                bad_tile = hand_tile
                break
        else:
            bad_tile = None
        if bad_tile is not None:
            board_before = engine.board.get_board_size()
            self.assertFalse(engine.make_move(player, bad_tile, "Left"))
            self.assertEqual(engine.board.get_board_size(), board_before)

        # Playing the legal move works and switches the turn
        self.assertTrue(manager.apply_action(("play", tile, side)) is None)
        self.assertIsNot(manager.get_current_player(), player)

    # ------------------------------------------------------- entry point
    def test_run_main_entry(self):
        import main

        screen, clock = main.initialize_pygame()
        self.assertIsNotNone(screen)
        game = main.create_game("pve", "hard", screen)
        self.assertIsNotNone(game.gm.engine)
        self.assertEqual(game.gm.target_score, 151)      # classic default
        game.update()
        game.draw()
        self.assertFalse(game.exit_to_menu)

        quick = main.create_game("pvp", None, screen, 80)  # menu choice
        self.assertEqual(quick.gm.target_score, 80)


if __name__ == "__main__":
    unittest.main()
