"""The active game screen: table, board layout, hands, boneyard, animations and input."""
import math
import threading

import pygame

from game.domino import Domino_Tile
from gui import theme
from gui.components import Button, draw_panel, draw_tile, draw_tile_back
from gui.theme import (WIDTH, HEIGHT, GOLD, GOLD_LIGHT, GOLD_DARK, IVORY, SAND, TURQUOISE, LAPIS_DARK,
                       CARNELIAN, draw_text, draw_frieze, draw_lotus, draw_ankh, vertical_gradient,
                       IS_WEB)  # [MOBILE-A] imported for the threading fallback

# --- layout constants -------------------------------------------------------
TABLE = pygame.Rect(40, 150, 1060, 388)         # the felt
PLAY_AREA = pygame.Rect(70, 160, 1000, 368)     # where board tiles may be placed
BONEYARD = pygame.Rect(1112, 150, 138, 388)
BOARD_L, BOARD_S = 64, 32                       # long / short side of a tile on the board
TURN_TILES = 2                                  # vertical tiles laid at every corner of the snake
TURN_RESERVE = BOARD_S                          # room kept free at the end of a row for the corner
START_DY = 50                                   # first row's distance below the top of PLAY_AREA
V_A_ON_TOP = True                               # draw_tile(horizontal=False) draws the first value on top
HAND_SHORT = 52                                 # short side of a hand tile
ANIM_MS = 380                                   # tile slide animation

# [MOBILE] Note: the constants above are in design pixels (1280x720 space).
# When the game runs on a phone or in a browser, pygame.SCALED (set in main.py)
# stretches the rendered 1280x720 surface to fill the actual screen, so these
# values do not need to be scaled manually.


def display_name(player):
    """Translate the internal player names for display."""
    return {"AI": theme.tr("ai_name"), "Player 1": theme.tr("p1"), "Player 2": theme.tr("p2")}.get(
        player.name, player.name)


class Game_Screen:
    def __init__(self, screen, game_manager):
        self.screen = screen
        self.gm = game_manager
        self.exit_to_menu = False
        self.static_bg = self._build_background()
        self.menu_btn_small = Button(WIDTH - 126, 5, 112, 34, "menu", small=True)
        self.again_btn = Button(WIDTH // 2 - 250, 470, 230, 58, "again")
        self.menu_btn = Button(WIDTH // 2 + 20, 470, 230, 58, "menu")
        self.ready_btn = Button(WIDTH // 2 - 130, 430, 260, 64, "ready")
        self._reset_round_state()
        self.gm.start()
        self._announce_opening()
        self.handover = self.gm.game_mode == "pvp"

    # ------------------------------------------------------------- state
    def _reset_round_state(self):
        self.selected_tile = None
        self.hand_rects = []
        self.slot_rects = {}
        self.anim = None
        self.message = ("", 0)
        self.next_action_time = 0
        self.pass_timer = None
        self.ai_thread = None
        self.ai_action = None
        self.ai_min_until = 0
        self.handover = False

    def new_round(self):
        self._reset_round_state()
        self.gm.new_round()
        self._announce_opening()
        self.handover = self.gm.game_mode == "pvp"

    def new_match(self):
        """Reset the match score and deal a fresh round (after the match ended)."""
        self._reset_round_state()
        self.gm.new_match()
        self._announce_opening()
        self.handover = self.gm.game_mode == "pvp"

    def _announce_opening(self):
        starter = self.gm.last_action[3]
        self.set_message(theme.tr("opens", display_name(starter)), 2500)
        self.next_action_time = pygame.time.get_ticks() + 900

    def set_message(self, text, duration=2200):
        self.message = (text, pygame.time.get_ticks() + duration)

    def _animating(self):
        return self.anim is not None and pygame.time.get_ticks() - self.anim["t0"] < ANIM_MS

    def view_player(self):
        """Whose hand is shown face-up at the bottom."""
        return self.gm.players[0] if self.gm.game_mode == "pve" else self.gm.get_current_player()

    def other_player(self, player):
        return [p for p in self.gm.players if p is not player][0]

    # ------------------------------------------------------------ update
    def update(self, game_state=None):
        """Advance the game: AI turns (in a worker thread on desktop / synchronously
        on the web), automatic passes, etc."""
        gm = self.gm
        now = pygame.time.get_ticks()
        if gm.is_game_over() or self.handover or self._animating() or now < self.next_action_time:
            return
        player = gm.get_current_player()
        if player.is_ai():
            self._update_ai(now)
        else:
            self._update_human(now)

    def _update_ai(self, now):
        """[MOBILE-D] Drive the AI's turn.

        Desktop (Pydroid / native) -> the search runs in a daemon thread so the
        window never freezes while the AI is "thinking".
        Web (Pygbag / Emscripten) -> Python threads are not allowed in the
        browser, so the search runs synchronously on the main thread. For a
        domino minimax with a shallow depth this is fast enough that the user
        only sees a brief pause, and the `ai_min_until` delay still gives the
        "AI is thinking..." animation time to show.
        """
        if IS_WEB:
            self._update_ai_sync(now)
        else:
            self._update_ai_threaded(now)

    def _update_ai_threaded(self, now):
        """Desktop path — original threading behaviour, unchanged."""
        if self.ai_thread is None:
            self.ai_min_until = now + 700              # small pause so moves feel natural
            self.ai_action = None
            self.ai_thread = threading.Thread(target=self._ai_worker, daemon=True)
            self.ai_thread.start()
        elif not self.ai_thread.is_alive() and now >= self.ai_min_until:
            action, self.ai_action, self.ai_thread = self.ai_action, None, None
            self._apply(action, from_pos=(WIDTH // 2, 60))

    def _update_ai_sync(self, now):
        """[MOBILE-D] Web fallback — run the search on the main thread.

        The state machine mirrors the threaded version:
          - First call: set the natural-pause deadline and mark "pending".
          - Subsequent calls: once the deadline has passed, actually compute
            the move (this is the synchronous bit) and apply it.
        """
        if self.ai_thread is None:
            self.ai_min_until = now + 700
            self.ai_action = None
            self.ai_thread = "pending"                  # marker — not a real Thread
        elif self.ai_thread == "pending" and now >= self.ai_min_until:
            self._ai_worker()                            # compute synchronously
            action = self.ai_action
            self.ai_action = None
            self.ai_thread = None
            if action is not None:
                self._apply(action, from_pos=(WIDTH // 2, 60))

    def _ai_worker(self):
        """Runs the AI search. On desktop this is invoked from a worker thread; on
        the web it is called synchronously from _update_ai_sync()."""
        try:
            self.ai_action = self.gm.ai_think()
        except Exception as exc:  # never leave the game stuck
            print("AI error, using fallback move:", exc)
            player = self.gm.get_current_player()
            moves = self.gm.engine.get_legal_moves(player)
            if moves:
                self.ai_action = ("play", moves[0][0], moves[0][1])
            elif self.gm.engine.can_draw(player):
                self.ai_action = ("draw",)
            else:
                self.ai_action = ("pass",)

    def _update_human(self, now):
        gm = self.gm
        player = gm.get_current_player()
        if gm.engine.get_legal_moves(player):
            self.pass_timer = None
            return
        if gm.engine.can_draw(player):
            self.pass_timer = None                             # waiting for the click on the boneyard
            return
        if self.pass_timer is None:                            # nothing to do: pass automatically
            self.pass_timer = now + 1400
            self.set_message(theme.tr("auto_pass"), 1400)
        elif now >= self.pass_timer:
            self.pass_timer = None
            self._apply(("pass",))

    def _apply(self, action, from_pos=None):
        """Apply an action to the game and start the matching animation / message."""
        gm = self.gm
        player = gm.get_current_player()
        now = pygame.time.get_ticks()
        if action[0] == "play":
            self.anim = {"side": str(action[2]).lower(),
                        "from": from_pos or (WIDTH // 2, 60), "t0": now}
            gm.apply_action(action)
        elif action[0] == "draw":
            gm.apply_action(action)
            self.next_action_time = now + 550
            if player.is_ai():
                self.set_message(theme.tr("drew", display_name(player)), 1200)
        else:
            gm.apply_action(action)
            self.next_action_time = now + 700
            self.set_message(theme.tr("passed", display_name(player)), 1600)
        self.selected_tile = None
        # hot-seat mode: hide the cards between turns
        if gm.game_mode == "pvp" and not gm.is_game_over() and gm.get_current_player() is not player:
            self.handover = True

    # ------------------------------------------------------------ events
    def handle_events(self, event):
        gm = self.gm
        if self.menu_btn_small.handle_event(event):
            self.exit_to_menu = True
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.exit_to_menu = True
            elif event.key == pygame.K_SPACE:
                self._try_human_draw()
            return
        if gm.is_game_over():
            if not self._animating():
                if self.again_btn.handle_event(event):
                    if gm.is_match_over():
                        self.new_match()      # target score reached: fresh match
                    else:
                        self.new_round()
                elif self.menu_btn.handle_event(event):
                    self.exit_to_menu = True
            return
        if self.handover:
            if self.ready_btn.handle_event(event):
                self.handover = False
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if gm.is_human_turn() and not self._animating():
                self._handle_click(event.pos)

    def _handle_click(self, pos):
        if self.selected_tile is not None and self.handle_move_selection(pos):
            return
        if self.handle_tile_selection(pos):
            return
        if BONEYARD.collidepoint(pos):
            self._try_human_draw()
            return
        self.selected_tile = None

    def _try_human_draw(self):
        gm = self.gm
        if gm.is_human_turn() and not gm.is_game_over() and not self.handover and not self._animating():
            player = gm.get_current_player()
            # Drawing is only legal with no legal move and a non-empty boneyard.
            if not gm.engine.get_legal_moves(player) and gm.engine.can_draw(player):
                self._apply(("draw",))

    def handle_tile_selection(self, position):
        """Click on a hand tile: play it directly if only one side fits, otherwise select it."""
        player = self.gm.get_current_player()
        for tile, rect in reversed(self.hand_rects):
            if rect.collidepoint(position):
                sides = self.gm.engine.get_valid_sides(tile)
                if not sides:
                    self.set_message(theme.tr("no_match"), 1200)
                elif len(sides) == 1:
                    self._apply(("play", tile, sides[0]), from_pos=rect.topleft)
                elif self.selected_tile == tile:
                    self.selected_tile = None
                else:
                    self.selected_tile = tile
                return True
        return False

    def handle_move_selection(self, position):
        """With a tile selected, click one of the glowing board slots to choose the side."""
        sides = self.gm.engine.get_valid_sides(self.selected_tile)
        for side in ("left", "right"):
            rect = self.slot_rects.get(side)
            if side in sides and rect and rect.inflate(16, 16).collidepoint(position):
                tile = self.selected_tile
                src = next((r for t, r in self.hand_rects if t == tile), pygame.Rect(WIDTH // 2, 600, 1, 1))
                self._apply(("play", tile, side), from_pos=src.topleft)
                return True
        return False

    # -------------------------------------------------------------- draw
    def _build_background(self):
        bg = vertical_gradient((WIDTH, HEIGHT), (58, 44, 30), (24, 18, 14))
        # sandstone shelf for the player's hand
        shelf = pygame.Rect(0, 545, WIDTH, HEIGHT - 545)
        bg.blit(vertical_gradient(shelf.size, SAND, (150, 120, 75)), shelf.topleft)
        pygame.draw.line(bg, GOLD, (0, 545), (WIDTH, 545), 4)
        draw_frieze(bg, pygame.Rect(0, 0, WIDTH, 44))
        # felt
        felt = vertical_gradient(TABLE.size, (24, 98, 122), (10, 50, 78))
        lattice = pygame.Surface(TABLE.size, pygame.SRCALPHA)
        for k in range(-TABLE.height, TABLE.width, 44):
            pygame.draw.line(lattice, (255, 255, 255, 14), (k, 0), (k + TABLE.height, TABLE.height), 1)
            pygame.draw.line(lattice, (255, 255, 255, 14), (k + TABLE.height, 0), (k, TABLE.height), 1)
        felt.blit(lattice, (0, 0))
        mask = pygame.Surface(TABLE.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=22)
        felt = felt.convert_alpha()
        felt.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        bg.blit(felt, TABLE.topleft)
        pygame.draw.rect(bg, GOLD, TABLE, 5, border_radius=22)
        pygame.draw.rect(bg, GOLD_DARK, TABLE.inflate(-16, -16), 2, border_radius=18)
        for corner in (TABLE.topleft, TABLE.topright, TABLE.bottomleft, TABLE.bottomright):
            pygame.draw.circle(bg, LAPIS_DARK, corner, 22)
            pygame.draw.circle(bg, GOLD, corner, 22, 3)
            draw_ankh(bg, corner[0], corner[1], 22, GOLD, 2)
        return bg

    def draw(self):
        self.screen.blit(self.static_bg, (0, 0))
        self.menu_btn_small.draw(self.screen)
        self.draw_opponent_info()
        self.draw_board()
        self.draw_boneyard()
        self.draw_player_hand()
        self.draw_turn_indicator()
        self.draw_game_status()
        if self.gm.is_game_over() and not self._animating():
            self.draw_winner()
        elif self.handover:
            self._draw_handover()

    # --- opponent ---------------------------------------------------------
    def draw_opponent_info(self):
        gm = self.gm
        opp = self.other_player(self.view_player())
        n = opp.get_hand_size()
        short = 26
        step = short + 5
        total = n * step - 5
        x0 = WIDTH // 2 - total // 2
        for i in range(n):
            draw_tile_back(self.screen, pygame.Rect(x0 + i * step, 52, short, short * 2))
        draw_text(self.screen, f"{display_name(opp)}  •  " + theme.tr("opp_tiles", n), (50, 62), 24, GOLD,
                  bold=True, anchor="left")
        if gm.game_mode == "pve":
            draw_text(self.screen, theme.tr("level", theme.tr(gm.difficulty)), (50, 90), 18, SAND, anchor="left")
            # [EDIT 1] Removed the agent.last_report line that used to appear below
            # "Level: Medium" (e.g. "Greedy best-first (score 1)"). This keeps the
            # opponent info area clean and avoids the extra descriptive sentence.

    # --- board ------------------------------------------------------------
    def _layout_arm(self, tiles, start_rect, arm):
        """Snake layout of one arm, in outward order: [(rect, swapped, horizontal), ...].

        A row keeps going until the next tile would leave PLAY_AREA. At that point the arm
        turns the corner: TURN_TILES tiles are laid vertically (going down) and the next row
        continues in the opposite direction, starting beside the lower half of the last
        vertical tile.
        """
        d = 1 if arm == "right" else -1                # current horizontal direction on screen
        edge = start_rect.right if d == 1 else start_rect.left
        cy = start_rect.centery                        # centre line of the current row
        turn_left = 0                                  # vertical tiles still to place in this corner
        v_x = 0                                        # left x of the vertical column being built
        v_bottom = 0                                   # bottom of the last vertical tile
        out = []
        for tile in tiles:
            if turn_left == 0:
                horizontal = not tile.is_double()
                w, h = (BOARD_L, BOARD_S) if horizontal else (BOARD_S, BOARD_L)
                new_edge = edge + d * w
                if d == 1:
                    fits = new_edge + TURN_RESERVE <= PLAY_AREA.right
                else:
                    fits = new_edge - TURN_RESERVE >= PLAY_AREA.left
                if fits:
                    r = pygame.Rect(edge if d == 1 else edge - w, 0, w, h)
                    r.centery = cy
                    edge = new_edge
                    out.append((r, (d == 1) != (arm == "right"), horizontal))
                    continue
                # [EDIT 3a] Before starting a corner, check whether there is enough
                # vertical room below for a full new row (2 vertical tiles + row
                # height). If the chain would spill past PLAY_AREA.bottom — and thus
                # overlap the player's hand shelf — we keep placing tiles in the
                # current horizontal row instead of turning. This keeps the snake
                # consistent and prevents tiles piling on top of each other / the
                # hand area when the chain gets very long.
                projected_bottom = cy + 2 * BOARD_L + BOARD_S // 2   # bottom of a future row
                if projected_bottom > PLAY_AREA.bottom:
                    # Not enough vertical room to turn: continue horizontally even
                    # though the tile slightly exceeds the side reserve.
                    r = pygame.Rect(edge if d == 1 else edge - w, 0, w, h)
                    r.centery = cy
                    edge = new_edge
                    out.append((r, (d == 1) != (arm == "right"), horizontal))
                    continue
                # no room for another tile in this row: start the corner
                v_x = edge if d == 1 else edge - BOARD_S
                v_bottom = cy - BOARD_S // 2           # upper half of the tile lines up with the row
                turn_left = TURN_TILES
            # a vertical tile of the corner (chain direction on screen: downwards)
            r = pygame.Rect(v_x, v_bottom, BOARD_S, BOARD_L)
            v_bottom = r.bottom
            turn_left -= 1
            out.append((r, (arm == "right") != V_A_ON_TOP, False))
            if turn_left == 0:                         # corner finished: new row, opposite direction
                cy = r.bottom - BOARD_S // 2           # lower half of the last vertical tile
                d = -d
                edge = r.right if d == 1 else r.left
        return out

    def _layout_board(self):
        """Positions for every board tile: list of (rect, swapped, horizontal) in chain order + slot rects."""
        board = self.gm.engine.board
        tiles = board.get_tiles()
        if not tiles:
            return [], {}
        s = board.start_index
        first = tiles[s]
        first_horizontal = not first.is_double()
        w, h = (BOARD_L, BOARD_S) if first_horizontal else (BOARD_S, BOARD_L)
        start = pygame.Rect(0, 0, w, h)
        start.center = (PLAY_AREA.centerx, PLAY_AREA.top + START_DY)
        right_tiles = tiles[s + 1:]
        left_tiles = list(reversed(tiles[:s]))
        right = self._layout_arm(right_tiles, start, "right")
        left = self._layout_arm(left_tiles, start, "left")
        placed = list(reversed(left)) + [(start, False, first_horizontal)] + right
        fake = Domino_Tile(0, 1)
        slots = {"right": self._layout_arm(right_tiles + [fake], start, "right")[-1][0],
                 "left": self._layout_arm(left_tiles + [fake], start, "left")[-1][0]}
        return placed, slots

    def draw_board(self):
        board = self.gm.engine.board
        tiles = board.get_tiles()
        placed, slots = self._layout_board()
        self.slot_rects = slots
        now = pygame.time.get_ticks()
        anim_index = None
        if self._animating():
            anim_index = len(tiles) - 1 if self.anim["side"] == "right" else 0
        for i, (tile, (rect, swapped, horizontal)) in enumerate(zip(tiles, placed)):
            rect = rect.copy()
            if i == anim_index:
                t = (now - self.anim["t0"]) / ANIM_MS
                t = 1 - (1 - t) ** 3
                fx, fy = self.anim["from"]
                rect.topleft = (int(fx + (rect.left - fx) * t), int(fy + (rect.top - fy) * t))
            a, b = tile.get_value()
            if swapped:
                a, b = b, a
            draw_tile(self.screen, rect, a, b, horizontal=horizontal)
        # glowing slots for the selected tile
        if self.selected_tile is not None and self.handover is False:
            pulse = 0.5 + 0.5 * math.sin(now / 160)
            for side in self.gm.engine.get_valid_sides(self.selected_tile):
                if side in slots:
                    r = slots[side]
                    glow = pygame.Surface(r.size, pygame.SRCALPHA)
                    pygame.draw.rect(glow, (*GOLD_LIGHT, int(60 + 80 * pulse)), glow.get_rect(), border_radius=8)
                    self.screen.blit(glow, r.topleft)
                    pygame.draw.rect(self.screen, GOLD_LIGHT, r, 3, border_radius=8)

    # --- boneyard ----------------------------------------------------------
    def draw_boneyard(self):
        gm = self.gm
        draw_panel(self.screen, BONEYARD, (8, 22, 60), 200)
        count = gm.engine.deck.remaining_count()
        cx, cy = BONEYARD.centerx, BONEYARD.top + 130
        for k in range(min(count, 4)):
            draw_tile_back(self.screen, pygame.Rect(cx - 34 + k * 5, cy - 52 - k * 5, 68, 104))
        if count == 0:
            draw_text(self.screen, "—", (cx, cy), 40, (160, 160, 160))
        draw_text(self.screen, theme.tr("boneyard", count), (cx, BONEYARD.top + 260), 20, IVORY)
        player = gm.get_current_player()
        if (gm.is_human_turn() and not gm.is_game_over() and not self.handover
                and not gm.engine.get_legal_moves(player)
                and gm.engine.can_draw(player)):
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 150)
            pygame.draw.rect(self.screen, GOLD_LIGHT, BONEYARD.inflate(6, 6), int(3 + 3 * pulse), border_radius=16)
            draw_text(self.screen, theme.tr("draw"), (cx, BONEYARD.top + 320), 32, GOLD_LIGHT, bold=True)

    # --- player hand -------------------------------------------------------
    def draw_player_hand(self):
        gm = self.gm
        viewer = self.view_player()
        tiles = viewer.get_hand()
        n = len(tiles)
        self.hand_rects = []
        label = theme.tr("hand_of", display_name(viewer)) if gm.game_mode == "pvp" else theme.tr("you")
        draw_text(self.screen, label, (50, 556), 22, LAPIS_DARK, bold=True, anchor="left", shadow=False)
        if n == 0 or self.handover:
            return
        gap = 10
        step = HAND_SHORT + gap
        if n * step - gap > 1000:
            step = (1000 - HAND_SHORT) / max(1, n - 1)
        total = int(step * (n - 1) + HAND_SHORT)
        x0 = (WIDTH - total) // 2
        my_turn = gm.get_current_player() is viewer and not gm.is_game_over()
        mouse = pygame.mouse.get_pos()
        for i, tile in enumerate(tiles):
            rect = pygame.Rect(int(x0 + i * step), 570, HAND_SHORT, HAND_SHORT * 2)
            playable = my_turn and bool(gm.engine.get_valid_sides(tile))
            hovered = rect.collidepoint(mouse) and my_turn
            if tile == self.selected_tile:
                rect.y -= 26
            elif hovered:
                rect.y -= 12
            glow = GOLD_LIGHT if (playable and my_turn and (tile == self.selected_tile or hovered)) else (
                GOLD if playable and my_turn else None)
            draw_tile(self.screen, rect, tile.left, tile.right, horizontal=False,
                      dim=my_turn and not playable, glow=glow)
            self.hand_rects.append((tile, rect))

    # --- status ------------------------------------------------------------
    def draw_turn_indicator(self):
        gm = self.gm
        if gm.is_game_over():
            return
        text, until = self.message
        now = pygame.time.get_ticks()
        player = gm.get_current_player()
        color = GOLD_LIGHT
        if now < until:
            label = text
        elif player.is_ai():
            label = theme.tr("ai_thinking").rstrip(".") + "." * (1 + (now // 400) % 3)
        elif gm.engine.can_draw(player) and not gm.engine.get_legal_moves(player):
            label = theme.tr("draw_hint")
            color = (255, 200, 120)
        elif gm.game_mode == "pve":
            label = theme.tr("your_turn")
        else:
            label = theme.tr("turn_of", display_name(player))
        draw_text(self.screen, label, (WIDTH // 2, 134), 28, color, bold=True)

    def draw_game_status(self):
        gm = self.gm
        a, b = gm.players
        # [EDIT 2] Score is now split across two lines instead of a single line.
        # Previously the whole score "Score: Player 10 | AI 0" was drawn on one
        # line at y=90, which could visually overlap with the opponent info on
        # the left side. Now player A's score is on the first line and player
        # B's score is on the second line, with "First to N" pushed down to a
        # third line. This prevents any horizontal overlap/collision.
        line1 = f"{theme.tr('score')}:  {display_name(a)} {gm.scores[a.name]}"
        line2 = f"{display_name(b)} {gm.scores[b.name]}"
        draw_text(self.screen, line1, (WIDTH - 30, 86), 20, IVORY, anchor="right")
        draw_text(self.screen, line2, (WIDTH - 30, 110), 20, IVORY, anchor="right")
        draw_text(self.screen, theme.tr("first_to", gm.target_score), (WIDTH - 30, 134), 16, SAND,
                  anchor="right")

    def draw_winner(self):
        gm = self.gm
        result = gm.round_result
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 150))
        self.screen.blit(veil, (0, 0))
        panel = pygame.Rect(WIDTH // 2 - 400, 170, 800, 400)
        draw_panel(self.screen, panel, (10, 22, 64), 240, GOLD, 22)
        draw_frieze(self.screen, pygame.Rect(panel.left + 20, panel.top + 14, panel.width - 40, 36))
        match_over = gm.is_match_over()
        winner = result["winner"]
        if match_over:
            champion = gm.get_match_winner()
            title = theme.tr("draw_game") if champion is None else theme.tr(
                "match_wins", display_name(champion))
        else:
            title = theme.tr("draw_game") if winner is None else theme.tr("wins", display_name(winner))
        draw_text(self.screen, title, (WIDTH // 2, 258), 64, GOLD, bold=True, title=True)
        reason = {"domino": "domino", "blocked": "blocked",
                  "draw": "blocked_draw"}[result["reason"]]
        draw_text(self.screen, theme.tr(reason), (WIDTH // 2, 336), 26, IVORY)
        if winner is not None:
            draw_text(self.screen, theme.tr("points", result["points"]), (WIDTH // 2, 384), 34,
                      GOLD_LIGHT, bold=True)
        a, b = gm.players
        if match_over:
            draw_text(self.screen, theme.tr("final_score", gm.scores[a.name], gm.scores[b.name]),
                      (WIDTH // 2, 426), 26, IVORY)
        else:
            draw_text(self.screen, theme.tr("match_score",
                      f"{display_name(a)} {gm.scores[a.name]} - {gm.scores[b.name]} {display_name(b)}"),
                      (WIDTH // 2, 426), 22, IVORY)
        self.again_btn.text = "new_match" if match_over else "again"
        self.again_btn.draw(self.screen)
        self.menu_btn.draw(self.screen)

    def _draw_handover(self):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((8, 16, 40, 250))
        self.screen.blit(veil, (0, 0))
        draw_frieze(self.screen, pygame.Rect(0, 240, WIDTH, 50))
        draw_frieze(self.screen, pygame.Rect(0, 560, WIDTH, 50))
        draw_text(self.screen, theme.tr("pass_device", display_name(self.gm.get_current_player())),
                  (WIDTH // 2, 360), 54, GOLD, bold=True, title=True)
        self.ready_btn.draw(self.screen)
