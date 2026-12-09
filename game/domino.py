"""Domino tiles and the deck / boneyard.

Every tile in the whole project (hands, board, boneyard, GUI, AI) is a
`Domino_Tile` object, so `get_value()`, `matches()`, `get_points()` etc.
work everywhere.
"""
import random


class Domino_Tile:
    """One tile of a double-six set. Values are 0..6."""

    def __init__(self, Left=-1, Right=-1):
        self.Right = Right
        self.Left = Left

    def get_value(self):
        return (self.Left, self.Right)

    def get_left_value(self):
        return self.Left

    def get_right_value(self):
        return self.Right

    @property
    def left(self):
        return self.Left

    @property
    def right(self):
        return self.Right

    def get_points(self):
        return self.Right + self.Left

    def is_double(self):
        return self.Right == self.Left

    def matches(self, number):
        return self.Right == number or self.Left == number

    def get_other_side(self, number):
        if self.Right == number:
            return self.Left
        elif self.Left == number:
            return self.Right
        return None

    def flip(self):
        self.Right, self.Left = self.Left, self.Right

    def __str__(self):
        return f"({self.Left} | {self.Right})"

    __repr__ = __str__

    def __eq__(self, other):
        # Mirrored tiles are the same tile: (2|5) == (5|2).
        if isinstance(other, Domino_Tile):
            return (self.Left == other.Left and self.Right == other.Right) or (
                self.Left == other.Right and self.Right == other.Left
            )
        if isinstance(other, tuple) and len(other) == 2:
            return (self.Left, self.Right) == other or (self.Left, self.Right) == (
                other[1],
                other[0],
            )
        return NotImplemented

    def __hash__(self):
        # Consistent with __eq__: mirrored tiles hash identically.
        return hash(tuple(sorted((self.Left, self.Right))))


class Domino_Deck:
    """The full double-six set (28 tiles). After the deal, the tiles left
    in the deck are the boneyard (see Game_Engine.start_game)."""

    def __init__(self):
        self.Tiles = []
        self.generate()

    def generate(self):
        """Create all 28 unique tiles (fresh objects)."""
        self.Tiles = [Domino_Tile(left, right)
                      for left in range(7) for right in range(left, 7)]

    def set_tiles(self, tiles):
        """Adopt an external list of tiles (kept for API compatibility)."""
        self.Tiles = list(tiles)

    def shuffle(self, tiles=None):
        """Shuffle the given list, or the deck itself when omitted."""
        random.shuffle(tiles if tiles is not None else self.Tiles)

    def is_empty(self):
        return len(self.Tiles) == 0

    def draw(self):
        if self.is_empty():
            return None
        return self.Tiles.pop()

    def remaining_count(self):
        return len(self.Tiles)
