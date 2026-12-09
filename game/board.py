class Domino_Board:
    """The domino chain on the table.

    `start_index` records where the opening tile sits inside `board_tiles`;
    it grows by one every time a tile is inserted on the left, so the GUI can
    rebuild the two arms of the snake layout around the opening tile.
    """

    def __init__(self):
        self.board_tiles = []
        self.left_end = None
        self.right_end = None
        self.start_index = 0

    def add_first_tile(self, tile):
        self.board_tiles.append(tile)
        self.left_end = tile.get_left_value()
        self.right_end = tile.get_right_value()
        self.start_index = len(self.board_tiles) - 1

    def place_left(self, tile):
        if tile.get_right_value() == self.left_end:
            self.board_tiles.insert(0, tile)
        else:
            tile.flip()
            self.board_tiles.insert(0, tile)
        self.left_end = tile.get_left_value()
        self.start_index += 1

    def place_right(self, tile):
        if tile.get_left_value() == self.right_end:
            self.board_tiles.append(tile)
        else:
            tile.flip()
            self.board_tiles.append(tile)
        self.right_end = tile.get_right_value()

    def get_left_end(self):
        return self.left_end

    def get_right_end(self):
        return self.right_end

    def get_tiles(self):
        return self.board_tiles.copy()

    def is_empty(self):
        return len(self.board_tiles) == 0

    def get_board_size(self):
        return len(self.board_tiles)

    def clear(self):
        self.board_tiles = []
        self.left_end = None
        self.right_end = None
        self.start_index = 0
