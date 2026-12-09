"""Entry point of the Egyptian Domino game.  Run:  python main.py

[MOBILE] This file now supports three runtime environments with the same code:

  1. Desktop (Windows / macOS / Linux):
        python main.py
     A resizable 1280x720 window is opened. pygame.SCALED keeps the internal
     coordinate system at 1280x720 even when the OS window is resized, so all
     layout constants in the gui/ modules remain valid.

  2. Android (Pydroid 3 or similar):
        Open main.py inside Pydroid 3 and press Play.
     The game launches in FULLSCREEN so it fills the phone screen. Touch
     events are converted to mouse events (see [MOBILE-F] below) so the
     existing click handling in menu.py / game_screen.py works unchanged.

  3. Web browser (Pygbag -> WebAssembly):
        pygbag --build Domino-AI
        Open the generated URL on any phone or computer.
     Python threads are not allowed in the browser, so the AI search runs
     synchronously instead of in a worker thread (see [MOBILE-D] in
     game_screen.py). The main loop is wrapped in `async def` and yields to
     the browser every frame with `await asyncio.sleep(0)`.

All environment detection lives in gui/theme.py (IS_WEB / IS_ANDROID / IS_MOBILE)
so the rest of the game does not need to import sys/os directly.
"""

import asyncio
import sys

import pygame

from game.game_manager import Game_Manager
from gui.menu import Main_Menu
from gui.game_screen import Game_Screen
from gui.theme import WIDTH, HEIGHT, IS_WEB, IS_MOBILE  # [MOBILE-A]

FPS = 60


def initialize_pygame():
    """[MOBILE-B] Initialise pygame and create the window.

    Desktop  -> resizable 1280x720 window with pygame.SCALED (Pygame keeps the
                internal coordinate system at 1280x720 and stretches the image
                to whatever the OS window size is).
    Mobile   -> FULLSCREEN window. pygame.SCALED still keeps the 1280x720
                internal layout and maps touch coordinates back into that
                1280x720 space, so no other module needs to know the real
                screen size.
    Web      -> same as mobile; Pygbag sets up the canvas fullscreen.
    """
    pygame.init()
    pygame.display.set_caption("Domino - Egyptian Edition | ALPANA ELAFDAL")
    flags = pygame.SCALED
    if IS_MOBILE:
        flags |= pygame.FULLSCREEN
    else:
        flags |= pygame.RESIZABLE
    try:
        screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    except pygame.error:                       # very old drivers / fallback
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
    return screen, pygame.time.Clock()


def create_game(mode, difficulty=None, screen=None, target_score=151):
    """Create a new game (Game_Manager + Game_Screen) for the selected mode.
    `target_score` is the total score the match is played to (classic: 151,
    or 80/120/150/180 chosen in the menu)."""
    manager = Game_Manager(game_mode=mode, difficulty=difficulty or "medium",
                            target_score=target_score)
    return Game_Screen(screen, manager)


def _convert_touch_event(event):
    """[MOBILE-F] Normalise touch / finger events into mouse events.

    On touchscreens pygame fires FINGERDOWN / FINGERUP / FINGERMOTION events
    (with normalised 0..1 coordinates) instead of MOUSEBUTTONDOWN etc.
    pygame.SCALED + a 1280x720 internal surface means we need to multiply the
    finger position by WIDTH/HEIGHT to get back into the design coordinate
    space that menu.py / game_screen.py / components.py all use.

    This keeps every click handler in the rest of the codebase unchanged —
    they only ever see MOUSEBUTTONDOWN / MOUSEMOTION / MOUSEBUTTONUP.
    """
    if event.type == pygame.FINGERDOWN:
        pos = (int(event.x * WIDTH), int(event.y * HEIGHT))
        return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})
    if event.type == pygame.FINGERUP:
        pos = (int(event.x * WIDTH), int(event.y * HEIGHT))
        return pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 1})
    if event.type == pygame.FINGERMOTION:
        pos = (int(event.x * WIDTH), int(event.y * HEIGHT))
        return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos, "buttons": (1, 0, 0)})
    return event


def handle_events(app):
    """Process application events. Returns False when the program should quit."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        event = _convert_touch_event(event)    # [MOBILE-F] touch -> mouse
        if app["view"] == "menu":
            app["menu"].handle_events(event)
        else:
            app["game"].handle_events(event)
    return True


def _step(app):
    """One frame of game logic + rendering. Shared by the sync and async loops."""
    if app["view"] == "menu":
        choice = app["menu"].get_selected_mode()
        if choice:
            if choice["mode"] == "exit":
                return False
            app["game"] = create_game(choice["mode"], choice["difficulty"], app["screen"],
                                      choice.get("target_score", 151))
            app["view"] = "game"
            app["menu"].reset()
        else:
            app["menu"].draw()
    else:
        game = app["game"]
        game.update()
        game.draw()
        if game.exit_to_menu:
            app["view"], app["game"] = "menu", None
    pygame.display.flip()
    return True


def run_game():
    """[MOBILE] Synchronous main loop — used on desktop and on Android (Pydroid 3)."""
    screen, clock = initialize_pygame()
    app = {"view": "menu", "menu": Main_Menu(screen), "game": None, "screen": screen}
    running = True
    while running:
        running = handle_events(app)
        if running:
            running = _step(app)
        clock.tick(FPS)
    pygame.quit()
    sys.exit()


async def run_game_async():
    """[MOBILE-C] Async main loop — used in the browser via Pygbag.

    The browser owns the main thread, so the Python loop must yield every
    frame with `await asyncio.sleep(0)`; otherwise the page freezes.
    """
    screen, clock = initialize_pygame()
    app = {"view": "menu", "menu": Main_Menu(screen), "game": None, "screen": screen}
    running = True
    while running:
        running = handle_events(app)
        if running:
            running = _step(app)
        clock.tick(FPS)
        await asyncio.sleep(0)                  # let the browser breathe
    pygame.quit()


if __name__ == "__main__":
    if IS_WEB:
        # Pygbag expects an async entry point — the generated JS shell drives
        # the event loop for us.
        asyncio.run(run_game_async())
    else:
        run_game()
