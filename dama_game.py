import json

class DamaGame:
    BOARD_SIZE = 8
    EMPTY = 0
    PLAYER1 = 1
    PLAYER2 = 2
    PLAYER1_KING = 3
    PLAYER2_KING = 4

    def __init__(self):
        self.board = [[self.EMPTY] * 8 for _ in range(8)]
        self.current_player = 1
        self.setup_board()
        self.must_capture_pos = None

    def setup_board(self):
        for row in range(3):
            for col in range(8):
                if (row + col) % 2 == 1:
                    self.board[row][col] = self.PLAYER2
        for row in range(5, 8):
            for col in range(8):
                if (row + col) % 2 == 1:
                    self.board[row][col] = self.PLAYER1

    def get_piece(self, row, col):
        return self.board[row][col]

    def is_valid_pos(self, row, col):
        return 0 <= row < 8 and 0 <= col < 8

    def is_opponent(self, piece, player):
        if piece == self.EMPTY:
            return False
        p = 1 if piece in (self.PLAYER1, self.PLAYER1_KING) else 2
        return p != player

    def is_king(self, piece):
        return piece in (self.PLAYER1_KING, self.PLAYER2_KING)

    def get_player(self, piece):
        if piece == self.EMPTY:
            return 0
        return 1 if piece in (self.PLAYER1, self.PLAYER1_KING) else 2

    def get_directions(self, piece):
        if self.is_king(piece):
            return [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        p = self.get_player(piece)
        fwd = -1 if p == 1 else 1
        return [(fwd, -1), (fwd, 1)]

    def get_normal_moves(self, row, col):
        piece = self.board[row][col]
        if piece == self.EMPTY:
            return []
        moves = []
        is_king = self.is_king(piece)
        for dr, dc in self.get_directions(piece):
            if is_king:
                nr, nc = row + dr, col + dc
                while self.is_valid_pos(nr, nc) and self.board[nr][nc] == self.EMPTY:
                    moves.append((nr, nc))
                    nr += dr
                    nc += dc
            else:
                nr, nc = row + dr, col + dc
                if self.is_valid_pos(nr, nc) and self.board[nr][nc] == self.EMPTY:
                    moves.append((nr, nc))
        return moves

    def get_captures_for(self, row, col, check_multi=True):
        piece = self.board[row][col]
        if piece == self.EMPTY:
            return []
        player = self.get_player(piece)
        is_king = self.is_king(piece)
        captures = []
        for dr, dc in self.get_directions(piece):
            if is_king:
                opponent_found = False
                mr, mc = row + dr, col + dc
                while self.is_valid_pos(mr, mc):
                    if self.board[mr][mc] != self.EMPTY:
                        if self.is_opponent(self.board[mr][mc], player) and not opponent_found:
                            opponent_found = True
                        else:
                            break
                        lr, lc = mr + dr, mc + dc
                        while self.is_valid_pos(lr, lc) and self.board[lr][lc] == self.EMPTY:
                            captures.append((lr, lc, mr, mc))
                            lr += dr
                            lc += dc
                        break
                    mr += dr
                    mc += dc
            else:
                mr, mc = row + dr, col + dc
                lr, lc = row + 2*dr, col + 2*dc
                if (self.is_valid_pos(mr, mc) and self.is_valid_pos(lr, lc)
                        and self.is_opponent(self.board[mr][mc], player)
                        and self.board[lr][lc] == self.EMPTY):
                    captures.append((lr, lc, mr, mc))
        return captures

    def all_captures_for_player(self, player):
        caps = []
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece != self.EMPTY and self.get_player(piece) == player:
                    pcaps = self.get_captures_for(r, c)
                    for cap in pcaps:
                        caps.append((r, c, cap[0], cap[1], cap[2], cap[3]))
        return caps

    def has_any_captures(self, player):
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece != self.EMPTY and self.get_player(piece) == player:
                    if self.get_captures_for(r, c):
                        return True
        return False

    def all_moves_for_player(self, player):
        moves = []
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece != self.EMPTY and self.get_player(piece) == player:
                    for m in self.get_normal_moves(r, c):
                        moves.append((r, c, m[0], m[1]))
        return moves

    def get_valid_moves(self, row, col):
        piece = self.board[row][col]
        if piece == self.EMPTY:
            return [], []
        player = self.get_player(piece)
        if player != self.current_player:
            return [], []
        if self.must_capture_pos and (row, col) != self.must_capture_pos:
            return [], []
        all_caps = self.all_captures_for_player(player)
        if all_caps:
            my_caps = self.get_captures_for(row, col)
            return [], [(c[0], c[1]) for c in my_caps]
        if self.must_capture_pos:
            return [], []
        return self.get_normal_moves(row, col), []

    def make_move(self, fr, fc, tr, tc):
        piece = self.board[fr][fc]
        if piece == self.EMPTY:
            return False, "empty"
        player = self.get_player(piece)
        if player != self.current_player:
            return False, "not_turn"
        all_caps = self.all_captures_for_player(player)
        if all_caps:
            found = False
            for cap in self.get_captures_for(fr, fc):
                if cap[0] == tr and cap[1] == tc:
                    found = True
                    self.board[tr][tc] = piece
                    self.board[fr][fc] = self.EMPTY
                    self.board[cap[2]][cap[3]] = self.EMPTY
                    self._check_promotion(tr, tc)
                    extra = self.get_captures_for(tr, tc)
                    if extra:
                        self.must_capture_pos = (tr, tc)
                        return True, "multi_capture"
                    self.must_capture_pos = None
                    self.current_player = 3 - player
                    return True, "ok"
            if not found and all_caps:
                return False, "must_capture"
        normal_moves = self.get_normal_moves(fr, fc)
        if (tr, tc) in normal_moves:
            self.board[tr][tc] = piece
            self.board[fr][fc] = self.EMPTY
            self._check_promotion(tr, tc)
            self.must_capture_pos = None
            self.current_player = 3 - player
            return True, "ok"
        return False, "invalid"

    def _check_promotion(self, row, col):
        piece = self.board[row][col]
        if piece == self.PLAYER1 and row == 0:
            self.board[row][col] = self.PLAYER1_KING
        elif piece == self.PLAYER2 and row == 7:
            self.board[row][col] = self.PLAYER2_KING

    def check_winner(self):
        p1, p2 = 0, 0
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece in (self.PLAYER1, self.PLAYER1_KING):
                    p1 += 1
                elif piece in (self.PLAYER2, self.PLAYER2_KING):
                    p2 += 1
        if p1 == 0:
            return 2
        if p2 == 0:
            return 1
        caps = self.all_captures_for_player(self.current_player)
        moves = self.all_moves_for_player(self.current_player)
        if not caps and not moves:
            return 3 - self.current_player
        return 0

    def to_dict(self):
        return {
            'board': self.board,
            'current_player': self.current_player,
            'must_capture_pos': self.must_capture_pos
        }

    @classmethod
    def from_dict(cls, data):
        game = cls.__new__(cls)
        game.board = data['board']
        game.current_player = data['current_player']
        game.must_capture_pos = data.get('must_capture_pos')
        return game

    def serialize(self):
        return json.dumps(self.to_dict())

    @staticmethod
    def deserialize(data):
        return DamaGame.from_dict(json.loads(data))
