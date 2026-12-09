"""Start screen, main menu, difficulty selection, target-score selection and rules screen."""
import pygame

from gui import theme
from gui.components import Button, draw_panel
from gui.theme import (WIDTH, HEIGHT, GOLD, IVORY, SAND, draw_text, draw_eye_of_horus, draw_frieze,
                       draw_pyramids_scene, LAPIS_DARK)

LEVELS = ["medium", "hard"]
# Total score of the match. 151 = classic dominoes; the other values are
# selectable in the menu (quick match to marathon).
TARGET_SCORES = [80, 120, 150, 151, 180]


class Main_Menu:
    """Screens: splash (Start) -> main menu -> difficulty (Player vs AI only)
    -> target score -> game. Rules screen from the main menu.

    get_selected_mode() returns
        {"mode": "pve"|"pvp"|"exit", "difficulty": str|None,
         "target_score": 80|120|150|151|180}
    """

    def __init__(self, screen):
        self.screen = screen
        self.state = "splash"
        self.selected = None          # set once mode + target score are chosen
        self._pending = None           # mode/difficulty chosen while the target screen is open
        self._target_keys = {f"target_{s}": s for s in TARGET_SCORES}
        self.background = pygame.Surface((WIDTH, HEIGHT))
        draw_pyramids_scene(self.background)
        self._build_buttons()

    # ------------------------------------------------------------- layout
    def _build_buttons(self):
        cx = WIDTH // 2
        target_row = [Button(155 + i * 200, 300, 170, 84, str(score), f"target_{score}")
                      for i, score in enumerate(TARGET_SCORES)]
        self.buttons = {
            "splash": [Button(cx - 190, 470, 380, 76, "start", "start")],
            "main": [Button(cx - 190, 290, 380, 62, "pve", "pve"),
                     Button(cx - 190, 368, 380, 62, "pvp", "pvp"),
                     Button(cx - 190, 446, 380, 62, "rules", "rules"),
                     Button(cx - 190, 524, 380, 62, "exit", "exit")],
            "difficulty": [Button(cx - 210, 240 + i * 92, 420, 62, lvl, lvl) for i, lvl in enumerate(LEVELS)]
                          + [Button(cx - 110, 620, 220, 54, "back", "back")],
            "target": target_row + [Button(cx - 110, 620, 220, 54, "back", "back")],
            "rules": [Button(cx - 110, 620, 220, 54, "back", "back")],
        }

    # --------------------------------------------------------------- draw
    def draw(self):
        self.screen.blit(self.background, (0, 0))
        draw_frieze(self.screen, pygame.Rect(0, 0, WIDTH, 52))
        draw_frieze(self.screen, pygame.Rect(0, HEIGHT - 52, WIDTH, 52))
        if self.state in ("splash", "main"):
            draw_eye_of_horus(self.screen, WIDTH // 2, 118, 150)
            draw_text(self.screen, theme.tr("title"), (WIDTH // 2, 210), 96, GOLD, bold=True, title=True)
            draw_text(self.screen, theme.tr("subtitle"), (WIDTH // 2, 262), 32, IVORY, title=True)
        elif self.state == "difficulty":
            draw_text(self.screen, theme.tr("choose_level"), (WIDTH // 2, 150), 52, GOLD, bold=True, title=True)
        elif self.state == "target":
            draw_text(self.screen, theme.tr("choose_target"), (WIDTH // 2, 150), 52, GOLD, bold=True, title=True)
            draw_text(self.screen, theme.tr("target_help"), (WIDTH // 2, 204), 24, SAND)
        elif self.state == "rules":
            draw_text(self.screen, theme.tr("rules"), (WIDTH // 2, 120), 52, GOLD, bold=True, title=True)

        if self.state == "rules":
            panel = pygame.Rect(WIDTH // 2 - 440, 170, 880, 420)
            draw_panel(self.screen, panel)
            for i, line in enumerate(theme.tr("rules_text")):
                draw_text(self.screen, line, (WIDTH // 2, 215 + i * 55), 26, IVORY)

        for button in self.buttons[self.state]:
            button.draw(self.screen)
        if self.state == "target":
            for i, score in enumerate(TARGET_SCORES):
                draw_text(self.screen, theme.tr(f"t{score}_d"), (240 + i * 200, 408), 20, SAND,
                          bold=True)

    # ------------------------------------------------------------- events
    def handle_events(self, event):
        for button in self.buttons[self.state]:
            if not button.handle_event(event):
                continue
            key = button.key
            if key == "start":
                self.state = "main"
            elif key == "pve":
                self.state = "difficulty"
            elif key == "pvp":
                self._pending = {"mode": "pvp", "difficulty": None}
                self.state = "target"
            elif key == "rules":
                self.state = "rules"
            elif key == "exit":
                self.selected = {"mode": "exit", "difficulty": None}
            elif key == "back":
                if self.state == "target" and self._pending:
                    self.state = "difficulty" if self._pending["mode"] == "pve" else "main"
                else:
                    self.state = "main"
            elif key in LEVELS:
                self._pending = {"mode": "pve", "difficulty": key}
                self.state = "target"
            elif key in self._target_keys:
                self.selected = dict(self._pending or {},
                                     target_score=self._target_keys[key])
            break

    def get_selected_mode(self):
        """Return the chosen mode dict once the player decided, else None.
        Keys: mode, difficulty (None in pvp), target_score."""
        return self.selected

    def reset(self):
        self.selected = None
        self._pending = None
        self.state = "main"
