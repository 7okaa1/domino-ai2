"""Reusable visual components: Button, Tile_Renderer, Text_Renderer (+ small drawing helpers)."""

import pygame

from gui import theme
from gui.theme import (
    GOLD,
    GOLD_DARK,
    GOLD_LIGHT,
    IVORY,
    LAPIS,
    LAPIS_DARK,
    LAPIS_LIGHT,
    CARNELIAN,
    BLACK,
    draw_text,
    draw_ankh,
)

# Pip positions on a 3x3 grid (col, row) for each number
PIP_GRID = {
    0: [],
    1: [(1, 1)],
    2: [(0, 0), (2, 2)],
    3: [(0, 0), (1, 1), (2, 2)],
    4: [(0, 0), (2, 0), (0, 2), (2, 2)],
    5: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2)],
    6: [(0, 0), (0, 1), (0, 2), (2, 0), (2, 1), (2, 2)],
}

PIP_COLORS = {
    1: CARNELIAN,
    2: LAPIS,
    3: (20, 120, 110),
    4: LAPIS_DARK,
    5: CARNELIAN,
    6: BLACK,
}


def draw_panel(surface, rect, color=(10, 20, 55), alpha=190, border=GOLD, radius=14):
    """Translucent rounded panel with a gold border."""
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*color, alpha), panel.get_rect(), border_radius=radius)
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, border, rect, 2, border_radius=radius)


def draw_half(surface, rect, number):
    """Draw the pips of one half of a tile inside `rect`."""
    cell = min(rect.width, rect.height) / 3.3
    radius = max(2, int(cell * 0.2))
    ox = rect.centerx - cell
    oy = rect.centery - cell
    for col, row in PIP_GRID[number]:
        center = (int(ox + col * cell), int(oy + row * cell))
        pygame.draw.circle(surface, PIP_COLORS[number], center, radius)
        pygame.draw.circle(
            surface,
            (255, 255, 255),
            (center[0] - 1, center[1] - 1),
            max(1, radius // 3),
        )


def draw_tile(surface, rect, first, second, horizontal, dim=False, glow=None):
    """Draw an ivory tile with gold frame. `first` = left/top half, `second` = right/bottom half."""
    if glow:
        halo = rect.inflate(14, 14)
        pygame.draw.rect(surface, glow, halo, 3, border_radius=10)
    shadow = rect.move(3, 4)
    pygame.draw.rect(surface, (0, 0, 0), shadow, border_radius=8)
    pygame.draw.rect(surface, IVORY, rect, border_radius=8)
    pygame.draw.rect(surface, GOLD, rect, 3, border_radius=8)
    if horizontal:
        half_a = pygame.Rect(rect.left, rect.top, rect.width // 2, rect.height)
        half_b = pygame.Rect(rect.centerx, rect.top, rect.width // 2, rect.height)
        pygame.draw.line(
            surface,
            GOLD_DARK,
            (rect.centerx, rect.top + 5),
            (rect.centerx, rect.bottom - 5),
            2,
        )
        pygame.draw.circle(surface, GOLD, rect.center, 3)
    else:
        half_a = pygame.Rect(rect.left, rect.top, rect.width, rect.height // 2)
        half_b = pygame.Rect(rect.left, rect.centery, rect.width, rect.height // 2)
        pygame.draw.line(
            surface,
            GOLD_DARK,
            (rect.left + 5, rect.centery),
            (rect.right - 5, rect.centery),
            2,
        )
        pygame.draw.circle(surface, GOLD, rect.center, 3)
    draw_half(surface, half_a, first)
    draw_half(surface, half_b, second)
    if dim:
        veil = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(veil, (20, 20, 40, 140), veil.get_rect(), border_radius=8)
        surface.blit(veil, rect.topleft)


def draw_tile_back(surface, rect, horizontal=False):
    """Face-down tile: lapis lazuli with a gold ankh."""
    pygame.draw.rect(surface, (0, 0, 0), rect.move(3, 4), border_radius=8)
    pygame.draw.rect(surface, LAPIS, rect, border_radius=8)
    pygame.draw.rect(surface, GOLD, rect, 2, border_radius=8)
    pygame.draw.rect(surface, LAPIS_LIGHT, rect.inflate(-10, -10), 1, border_radius=6)
    draw_ankh(
        surface, rect.centerx, rect.centery, min(rect.width, rect.height) * 0.6, GOLD, 2
    )


class Button:
    """Egyptian styled button (lapis body, gold frame)."""

    def __init__(self, x, y, width, height, text, key=None, small=False):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text  # text key (if in theme.TEXT) or literal text
        self.key = key
        self.enabled = True
        self.hover = False
        self.small = small

    def label(self):
        return theme.tr(self.text) if self.text in theme.TEXT else self.text

    def draw(self, screen):
        top = LAPIS_LIGHT if (self.hover and self.enabled) else LAPIS
        body = theme.vertical_gradient(self.rect.size, top, LAPIS_DARK).convert_alpha()
        mask = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=12)
        body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        screen.blit(body, self.rect.topleft)
        border = GOLD_LIGHT if (self.hover and self.enabled) else GOLD
        pygame.draw.rect(
            screen,
            border if self.enabled else (110, 110, 110),
            self.rect,
            3,
            border_radius=12,
        )
        color = IVORY if self.enabled else (150, 150, 150)
        draw_text(
            screen,
            self.label(),
            self.rect.center,
            22 if self.small else 30,
            color,
            bold=True,
        )

    def handle_event(self, event):
        """Update hover state; return True when the button was clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.enabled and self.is_clicked(event.pos)
        return False

    def is_clicked(self, position):
        return self.rect.collidepoint(position)


class Tile_Renderer:
    """Draws one domino tile and answers mouse questions about it."""

    def __init__(self, tile, x, y, horizontal=False, short=52):
        self.tile = tile
        self.horizontal = horizontal
        long_side = short * 2
        w, h = (long_side, short) if horizontal else (short, long_side)
        self.rect = pygame.Rect(x, y, w, h)
        self.highlight = None
        self.dim = False

    def draw(self, screen, swapped=False):
        a, b = self.tile.get_value()
        if swapped:
            a, b = b, a
        draw_tile(screen, self.rect, a, b, self.horizontal, self.dim, self.highlight)

    def get_rect(self):
        return self.rect

    def is_clicked(self, position):
        return self.rect.collidepoint(position)


class Text_Renderer:
    """Small helper to draw text with a fixed style."""

    def __init__(self, size=26, color=IVORY, bold=False, anchor="center"):
        self.size, self.color, self.bold, self.anchor = size, color, bold, anchor

    def draw(self, screen, text, position):
        return draw_text(
            screen, text, position, self.size, self.color, self.bold, anchor=self.anchor
        )
