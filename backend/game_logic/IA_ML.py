import numpy as np
import random
import pickle
from sklearn.ensemble import RandomForestClassifier
from os.path import exists

# --- BOARD LOGIC ---
def initialize_board():
    board = np.full((8, 8), '.', dtype=str)
    board[3, 3], board[4, 4] = 'O', 'O'
    board[3, 4], board[4, 3] = 'X', 'X'
    return board

def print_board(board):
    print("  A B C D E F G H")
    for i in range(8):
        print(i + 1, ' '.join(board[i]))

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
    return [(r, c) for r in range(8) for c in range(8) if is_valid_move(board, r, c, player)]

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

# --- ML FUNCTIONS ---
def board_to_features(board, player):
    mapping = {'.': 0, 'X': 1, 'O': -1}
    features = [mapping[cell] for row in board for cell in row]
    features.append(1 if player == 'X' else -1)
    return features

def save_training_example(board, player, move, file="training_data.npy"):
    X = board_to_features(board, player)
    y = move[0]*8 + move[1]
    new_data = [(X, y)]
    if exists(file):
        existing_data = list(np.load(file, allow_pickle=True))
        new_data = existing_data + new_data
    np.save(file, new_data)

def train_model_from_saved_data(file="training_data.npy"):
    data = np.load(file, allow_pickle=True)
    X, y = zip(*data)
    clf = RandomForestClassifier(n_estimators=100)
    clf.fit(X, y)
    with open("othello_model.pkl", "wb") as f:
        pickle.dump(clf, f)
    print("✅ Modèle réentraîné avec", len(X), "exemples.")

def load_model():
    with open("othello_model.pkl", "rb") as f:
        return pickle.load(f)

# --- AI MOVE ---
def ai_move(board, player, model):
    moves = get_valid_moves(board, player)
    if not moves:
        return None
    features = board_to_features(board, player)
    predicted_move = model.predict([features])[0]
    row, col = divmod(predicted_move, 8)
    if (row, col) not in moves:
        row, col = random.choice(moves)
    save_training_example(board, player, (row, col))
    return (row, col)

# --- GAME LOOP ---
def play_othello():
    board = initialize_board()
    player = 'X'
    model = load_model()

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
            move = input("Enter your move (e.g., E3 or 'retrain'): ")
            if move.lower() == 'retrain':
                train_model_from_saved_data()
                model = load_model()
                continue
            if len(move) != 2 or move[0] not in 'ABCDEFGH' or move[1] not in '12345678':
                print("Invalid move. Try again.")
                continue
            col, row = ord(move[0]) - ord('A'), int(move[1]) - 1
            if (row, col) not in moves:
                print("Invalid move. Try again.")
                continue
        else:
            row, col = ai_move(board, player, model)
            print(f"AI plays {chr(col + ord('A'))}{row + 1}")

        apply_move(board, row, col, player)
        player = 'O' if player == 'X' else 'X'

    print_board(board)
    count_x, count_o = np.sum(board == 'X'), np.sum(board == 'O')
    print(f"Final score: X={count_x}, O={count_o}")
    print("Winner: " + ("X" if count_x > count_o else "O" if count_o > count_x else "Tie"))


def get_ai_move_ML_from_json(data):
    """
    data: {
        "board": [list of 8 lists],
        "player": -1 or 1
    }
    Returns: (row, col) tuple or None
    """
    board_list = data["board"]
    player = 'O' if data["player"] == -1 else 'X'

    board = np.array([
        ["." if cell == 0 else "O" if cell == -1 else "X" for cell in row]
        for row in board_list
    ], dtype=str)

    model = load_model()
    return ai_move(board, player, model)

    
if __name__ == "__main__":
    from os.path import exists

    # Si pas de modèle mais des données, on entraîne automatiquement
    if not exists("othello_model.pkl") and exists("training_data.npy"):
        print("🔁 Aucun modèle trouvé. Entraînement automatique en cours...")
        train_model_from_saved_data()

    # Si aucun fichier de données, on le crée vide pour éviter l'erreur
    if not exists("training_data.npy"):
        print("📂 Aucun fichier de données trouvé. Création d'un fichier vide.")
        np.save("training_data.npy", [])

    play_othello()
