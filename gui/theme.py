"""Egyptian colour palette, fonts, on-screen texts and procedural drawing helpers (no image files needed)."""
import math
import os
import sys

import pygame

# [MOBILE-E] Environment detection --------------------------------------------
# These flags are used by main.py (to pick the right window flags) and by
# game_screen.py (to switch the AI search between threading on desktop and a
# synchronous fallback on the web, where Python threads are not available).
#
# - IS_WEB       : True when running in a browser via Pygbag (WebAssembly). On
#                 Emscripten, sys.platform is "emscripten".
# - IS_ANDROID   : True when running on Android (e.g. via Pydroid 3). We
#                  check the well-known ANDROID_* env vars and the existence
#                  of /system/build.prop.
# - IS_IOS       : True when running on iOS (rare path).
# - IS_MOBILE    : True for any of the above; used to enable fullscreen and
#                  touch-event normalisation in main.py.
IS_WEB = sys.platform == "emscripten"
IS_ANDROID = ("ANDROID_ROOT" in os.environ or "ANDROID_DATA" in os.environ
              or os.path.exists("/system/build.prop"))
IS_IOS = sys.platform == "ios"
IS_MOBILE = IS_WEB or IS_ANDROID or IS_IOS

# ------------------------------------------------------------------ palette
GOLD = (212, 175, 55)
GOLD_LIGHT = (245, 215, 110)
GOLD_DARK = (150, 115, 25)
LAPIS = (24, 52, 112)
LAPIS_DARK = (12, 28, 70)
LAPIS_LIGHT = (45, 90, 170)
TURQUOISE = (38, 166, 154)
CARNELIAN = (178, 58, 38)
SAND = (232, 211, 162)
SAND_DARK = (196, 165, 110)
IVORY = (250, 244, 224)
BLACK = (24, 20, 16)
WHITE = (255, 255, 255)
SHADOW = (0, 0, 0, 90)

# [MOBILE] WIDTH/HEIGHT are kept as the *design* resolution. The actual window
# can be any size on the host device: pygame.SCALED (set in main.py) keeps the
# internal coordinate system at 1280x720 and stretches the rendered image to
# fit the OS window/screen. This means all layout constants in game_screen.py,
# menu.py and components.py keep working unchanged on phones and tablets — the
# only place that talks to the real screen is main.py.
WIDTH, HEIGHT = 1280, 720

# ------------------------------------------------------------------- texts
# All on-screen texts live here (easy to edit in one place). {} = placeholder filled by tr().
TEXT = {
    "title": 'DOMINO',
    "subtitle": 'Egyptian Edition',
    "start": 'Start Game',
    "pve": 'Player vs AI',
    "pvp": 'Player vs Player',
    "rules": 'How to Play',
    "exit": 'Exit',
    "back": 'Back',
    "choose_level": 'Choose the difficulty',
    "easy": 'Easy',
    "medium": 'Medium',
    "hard": 'Hard',
    "expert": 'Expert',
    "easy_d": 'Mostly random moves',
    "medium_d": 'Greedy + heuristic (BFS/DFS)',
    "hard_d": 'Minimax + Alpha-Beta',
    "expert_d": 'Deep Minimax + A* + inference',
    "your_turn": 'Your turn',
    "turn_of": 'Turn: {}',
    "ai_thinking": 'AI is thinking...',
    "draw_hint": 'No move! Click the boneyard to draw',
    "auto_pass": 'No move and boneyard is empty: pass',
    "boneyard": 'Boneyard: {}',
    "opp_tiles": '{} tiles',
    "wins": '{} wins!',
    "draw_game": "It's a draw!",
    "domino": 'Domino! Hand emptied',
    "blocked": 'Blocked game - lowest points wins',
    "blocked_draw": 'Blocked game - equal points: round drawn',
    "points": '+{} points',
    "again": 'Play again',
    "menu": 'Main menu',
    "score": 'Score',
    "choose_target": 'Choose the total score',
    "target_help": 'Rounds repeat until a player reaches this score',
    "t80_d": 'Quick match',
    "t120_d": 'Short match',
    "t150_d": 'Long match',
    "t151_d": 'Classic dominoes',
    "t180_d": 'Marathon',
    "first_to": 'First to {}',
    "match_wins": '{} wins the match!',
    "final_score": 'Final score: {} - {}',
    "match_score": 'Match: {}',
    "new_match": 'New match',
    "ready": "I'm ready",
    "pass_device": 'Pass the device to {}',
    "level": 'Level: {}',
    "ai_name": 'AI',
    "draw": 'Draw',
    "drew": '{} drew a tile',
    "passed": '{} passed',
    "opens": '{} opens the game',
    "no_match": "This tile doesn't fit",
    "hand_of": "{}'s tiles",
    "you": 'You',
    "p1": 'Player1',
    "p2": 'Player2',
    "rules_text": [
        'Double-six set: 28 tiles, 7 tiles each, 14 in the boneyard.',
        'The owner of the highest double starts.',
        'Match one open end of the chain with the same number.',
        'No move? Draw from the boneyard until you can play.',
        'Boneyard empty and no move? You pass.',
        'First to empty his hand wins the round.',
        'Blocked game: the lowest remaining points wins.',
        'The winner scores the pips left in the loser hand.',
        'Rounds repeat until someone reaches the total score (classic: 151).',
    ],
}


def tr(key, *args):
    """Return the text for `key`, filling the {} placeholders with args."""
    text = TEXT[key]
    if isinstance(text, str) and args:
        text = text.format(*args)
    return text


# -------------------------------------------------------------------- fonts
_FONT_CACHE = {}
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_font(size, bold=False, title=False):
    """Use any .ttf dropped into assets/fonts, otherwise fall back to system fonts."""
    key = (size, bold, title)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    font = None
    fonts_dir = os.path.join(_BASE, "assets", "fonts")
    if os.path.isdir(fonts_dir):
        for name in sorted(os.listdir(fonts_dir)):
            if name.lower().endswith((".ttf", ".otf")):
                font = pygame.font.Font(os.path.join(fonts_dir, name), size)
                break
    if font is None:
        names = ("georgia,cambria,timesnewroman,dejavuserif" if title
                 else "segoeui,verdana,arial,dejavusans")
        font = pygame.font.SysFont(names, size, bold=bold)
    _FONT_CACHE[key] = font
    return font


# ---------------------------------------------------------- drawing helpers
def draw_text(surface, text, pos, size=28, color=IVORY, bold=False, title=False,
              anchor="center", shadow=True):
    """Draw (translated/shaped) text. anchor: center | left | right | midtop."""
    font = get_font(size, bold, title)
    img = font.render(text, True, color)
    rect = img.get_rect()
    anchor = {"left": "midleft", "right": "midright"}.get(anchor, anchor)   # tuple-capable rect anchors
    setattr(rect, anchor, pos)
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        sh.set_alpha(120)
        surface.blit(sh, rect.move(2, 2))
    surface.blit(img, rect)
    return rect


def vertical_gradient(size, top, bottom):
    surf = pygame.Surface(size)
    w, h = size
    for y in range(h):
        t = y / max(1, h - 1)
        pygame.draw.line(surf, tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)), (0, y), (w, y))
    return surf


def draw_ankh(surface, cx, cy, size, color=GOLD, width=None):
    """The Egyptian ankh (symbol of life)."""
    width = width or max(2, size // 6)
    r = size * 0.28
    pygame.draw.circle(surface, color, (int(cx), int(cy - size * 0.28)), int(r), width)
    pygame.draw.line(surface, color, (cx, cy - size * 0.28 + r), (cx, cy + size * 0.5), width)
    pygame.draw.line(surface, color, (cx - size * 0.3, cy + size * 0.02), (cx + size * 0.3, cy + size * 0.02), width)


def draw_eye_of_horus(surface, cx, cy, w, color=GOLD):
    """A simplified Eye of Horus."""
    h = w * 0.42
    lw = max(2, int(w * 0.035))
    top = [(cx - w / 2 + w * t / 20, cy - math.sin(math.pi * t / 20) * h * 0.55 + (t - 10) * 0.0)
           for t in range(21)]
    bottom = [(cx - w / 2 + w * t / 20, cy + math.sin(math.pi * t / 20) * h * 0.3) for t in range(21)]
    pygame.draw.lines(surface, color, False, top, lw + 1)
    pygame.draw.lines(surface, color, False, bottom, lw)
    pygame.draw.circle(surface, color, (int(cx), int(cy)), int(h * 0.3))
    pygame.draw.circle(surface, LAPIS_DARK, (int(cx), int(cy)), int(h * 0.15))
    # brow, tear line and spiral
    pygame.draw.lines(surface, color, False,
                      [(cx - w / 2 + w * t / 20, cy - h * 0.85 - math.sin(math.pi * t / 20) * h * 0.2) for t in range(21)], lw)
    pygame.draw.line(surface, color, (cx - w * 0.1, cy + h * 0.3), (cx - w * 0.15, cy + h * 0.9), lw + 1)
    pygame.draw.line(surface, color, (cx - w * 0.15, cy + h * 0.9), (cx - w * 0.3, cy + h * 0.9), lw + 1)
    pygame.draw.circle(surface, color, (int(cx - w * 0.38), int(cy + h * 0.9)), int(h * 0.16), lw)
    pygame.draw.line(surface, color, (cx + w / 2, cy), (cx + w * 0.62, cy + h * 0.5), lw + 1)


def draw_lotus(surface, cx, cy, size, color=TURQUOISE):
    for ang in (-50, -25, 0, 25, 50):
        a = math.radians(ang - 90)
        tip = (cx + math.cos(a) * size, cy + math.sin(a) * size)
        left = (cx + math.cos(a - 0.35) * size * 0.45, cy + math.sin(a - 0.35) * size * 0.45)
        right = (cx + math.cos(a + 0.35) * size * 0.45, cy + math.sin(a + 0.35) * size * 0.45)
        pygame.draw.polygon(surface, color, [(cx, cy), left, tip, right])
        pygame.draw.polygon(surface, GOLD_DARK, [(cx, cy), left, tip, right], 1)


def draw_frieze(surface, rect, base=LAPIS_DARK, line=GOLD):
    """A decorative band: gold lines, ankhs, lotus flowers and zig-zag water."""
    pygame.draw.rect(surface, base, rect)
    pygame.draw.line(surface, line, (rect.left, rect.top + 3), (rect.right, rect.top + 3), 2)
    pygame.draw.line(surface, line, (rect.left, rect.bottom - 4), (rect.right, rect.bottom - 4), 2)
    step = max(rect.height + 14, 40)
    mid = rect.centery
    i = 0
    for x in range(rect.left + step // 2, rect.right, step):
        if i % 3 == 0:
            draw_ankh(surface, x, mid, rect.height * 0.55, line, 2)
        elif i % 3 == 1:
            draw_lotus(surface, x, mid + rect.height * 0.25, rect.height * 0.4, TURQUOISE)
        else:
            pts = [(x - 14 + k * 7, mid + (5 if k % 2 else -5)) for k in range(5)]
            pygame.draw.lines(surface, TURQUOISE, False, pts, 2)
        i += 1


def draw_pyramids_scene(surface):
    """Menu background: desert sunset, sun disc, pyramids and the Nile."""
    w, h = surface.get_size()
    surface.blit(vertical_gradient((w, h), (20, 30, 80), (236, 160, 80)), (0, 0))
    sun = (int(w * 0.72), int(h * 0.58))
    for r, a in ((190, 30), (150, 50), (110, 90)):
        glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 210, 120, a), (r, r), r)
        surface.blit(glow, (sun[0] - r, sun[1] - r))
    pygame.draw.circle(surface, (255, 226, 140), sun, 80)
    pygame.draw.rect(surface, SAND_DARK, (0, int(h * 0.66), w, int(h * 0.34)))
    for (bx, bw, bh, col) in ((0.18, 360, 250, (170, 130, 75)), (0.34, 250, 170, (150, 112, 62)),
                              (0.05, 190, 120, (130, 96, 52))):
        x = int(w * bx)
        base_y = int(h * 0.68)
        pygame.draw.polygon(surface, col, [(x, base_y), (x + bw // 2, base_y - bh), (x + bw, base_y)])
        pygame.draw.polygon(surface, tuple(int(c * 0.72) for c in col),
                            [(x + bw // 2, base_y - bh), (x + bw, base_y), (x + bw // 2 + 6, base_y)])
    nile = pygame.Rect(0, int(h * 0.84), w, int(h * 0.16))
    surface.blit(vertical_gradient(nile.size, (40, 120, 150), (14, 60, 100)), nile.topleft)
    for row in range(3):
        y = nile.top + 14 + row * 18
        pts = [(x, y + math.sin((x + row * 30) / 22) * 3) for x in range(0, w, 8)]
        pygame.draw.lines(surface, (150, 210, 220), False, pts, 1)
