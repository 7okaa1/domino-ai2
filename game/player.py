class Player:
    """A human or AI participant. `hand` holds Domino_Tile objects."""

    def __init__(self, name, player_type):
        self.name = name
        self.player_type = player_type  # "human" or "ai"
        self.hand = []

    def add_tile(self, tile):
        self.hand.append(tile)

    def remove_tile(self, tile):
        if tile in self.hand:
            self.hand.remove(tile)

    def has_tile(self, tile):
        return tile in self.hand

    def get_hand(self):
        return self.hand.copy()

    def get_hand_size(self):
        return len(self.hand)

    def get_total_points(self):
        total_points = 0
        for tile in self.hand:
            total_points += tile.get_points()
        return total_points

    def has_empty_hand(self):
        return len(self.hand) == 0

    def get_matching_tiles(self, number):
        matching_tiles = []
        for tile in self.hand:
            if tile.matches(number):
                matching_tiles.append(tile)
        return matching_tiles

    def is_ai(self):
        return str(self.player_type).lower() == "ai"
