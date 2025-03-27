import numpy as np

def initialize_board():
    board = np.full((8, 8), '.', dtype=str)
    board[3, 3], board[4, 4] = 'O', 'O'
    board[3, 4], board[4, 3] = 'X', 'X'
    return board

def print_board(board):
    print("  A B C D E F G H")
    for i in range(8):
        print(i+1, ' '.join(board[i]))

def is_valid_move(board, row, col, player):
    if board[row, col] != '.':
        return False

    opponent = 'O' if player == 'X' else 'X'
    directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

    for dr, dc in directions:
        r, c = row + dr, col + dc
        found_opponent = False

        while 0 <= r < 8 and 0 <= c < 8 and board[r, c] == opponent:
            found_opponent = True
            r += dr
            c += dc

        if found_opponent and 0 <= r < 8 and 0 <= c < 8 and board[r, c] == player:
            return True

    return False

def get_valid_moves(board, player):
    moves = [(r, c) for r in range(8) for c in range(8) if is_valid_move(board, r, c, player)]
    return moves

def apply_move(board, row, col, player):
    board[row, col] = player
    opponent = 'O' if player == 'X' else 'X'
    directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

    for dr, dc in directions:
        r, c = row + dr, col + dc
        flip = []
        while 0 <= r < 8 and 0 <= c < 8 and board[r, c] == opponent:
            flip.append((r, c))
            r += dr
            c += dc

        if flip and 0 <= r < 8 and 0 <= c < 8 and board[r, c] == player:
            for fr, fc in flip:
                board[fr, fc] = player

def evaluate_board(board, player):
    return np.sum(board == player) - np.sum(board == ('O' if player == 'X' else 'X'))

def minimax(board, depth, maximizing, player):
    opponent = 'O' if player == 'X' else 'X'
    valid_moves = get_valid_moves(board, player if maximizing else opponent)

    if depth == 0 or not valid_moves:
        return evaluate_board(board, player), None

    if maximizing:
        max_eval = float('-inf')
        best_move = None
        for move in valid_moves:
            new_board = board.copy()
            apply_move(new_board, move[0], move[1], player)
            eval, _ = minimax(new_board, depth - 1, False, player)
            if eval > max_eval:
                max_eval = eval
                best_move = move
        return max_eval, best_move
    else:
        min_eval = float('inf')
        for move in valid_moves:
            new_board = board.copy()
            apply_move(new_board, move[0], move[1], opponent)
            eval, _ = minimax(new_board, depth - 1, True, player)
            if eval < min_eval:
                min_eval = eval
        return min_eval, None

def ai_move(board, player):
    _, best_move = minimax(board, 3, True, player)
    return best_move

def get_ai_move_from_json(data):
    """
    data: {
        "board": [list of 8 strings],
        "player": "O" or "X"
    }
    Returns: (row, col) tuple or None
    """
    board_list = data["board"]
    player = "O" if data["player"] == -1 else "X" # Convert player from -1/1 to O/X

    # Convert integer board to numpy array
    board = np.array([
        ["." if cell == 0 else "O" if cell == -1 else "X" for cell in row]
        for row in board_list
    ], dtype=str)
    return ai_move(board, player)

def play_othello():
    board = initialize_board()
    player = 'X'  # Human player starts

    while True:
        print_board(board)
        moves = get_valid_moves(board, player)

        if not moves:
            print(f"{player} cannot play, turn skipped.")
            player = 'O' if player == 'X' else 'X'
            if not get_valid_moves(board, player):
                break
            continue

        if player == 'X':
            move = input("Enter your move (e.g., E3): ")
            if len(move) != 2 or move[0] not in 'ABCDEFGH' or move[1] not in '12345678':
                print("Invalid move. Try again.")
                continue
            col, row = ord(move[0]) - ord('A'), int(move[1]) - 1
            if (row, col) not in moves:
                print("Invalid move. Try again.")
                continue
        else:
            row, col = ai_move(board, player)
            print(f"AI plays {chr(col + ord('A'))}{row + 1}")

        apply_move(board, row, col, player)
        player = 'O' if player == 'X' else 'X'

    print_board(board)
    count_x, count_o = np.sum(board == 'X'), np.sum(board == 'O')
    print(f"Final score: X={count_x}, O={count_o}")
    print("Winner: " + ("X" if count_x > count_o else "O" if count_o > count_x else "Tie"))

if __name__ == "__main__":
    play_othello()
