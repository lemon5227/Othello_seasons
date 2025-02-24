from flask import Flask, jsonify
from flask_socketio import SocketIO
import numpy as np
import random

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# Directions pour les mouvements (haut, bas, gauche, droite et diagonales)
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]

# Initialisation du plateau
def init_board():
    board = np.full((8, 8), None)
    board[3][3] = 'white'
    board[3][4] = 'black'
    board[4][3] = 'black'
    board[4][4] = 'white'
    return board

# Vérifie si un mouvement est valide
def is_valid_move(board, row, col, player):
    if board[row, col] is not None:
        return False
    
    opponent = 'white' if player == 'black' else 'black'
    
    for dx, dy in DIRECTIONS:
        x, y = row + dx, col + dy
        found_opponent = False

        while 0 <= x < 8 and 0 <= y < 8 and board[x, y] == opponent:
            found_opponent = True
            x += dx
            y += dy
        
        if found_opponent and 0 <= x < 8 and 0 <= y < 8 and board[x, y] == player:
            return True
    
    return False

# Récupère les mouvements valides
def get_valid_moves(board, player):
    moves = [(r, c) for r in range(8) for c in range(8) if is_valid_move(board, r, c, player)]
    return moves

# Applique un mouvement et retourne les pions capturés
def apply_move(board, row, col, player):
    board[row, col] = player
    opponent = 'white' if player == 'black' else 'black'
    flipped_cells = []

    for dx, dy in DIRECTIONS:
        x, y = row + dx, col + dy
        flipped = []

        while 0 <= x < 8 and 0 <= y < 8 and board[x, y] == opponent:
            flipped.append((x, y))
            x += dx
            y += dy

        if flipped and 0 <= x < 8 and 0 <= y < 8 and board[x, y] == player:
            flipped_cells.extend(flipped)

    for x, y in flipped_cells:
        board[x, y] = player

    return board

# Choisit le meilleur mouvement pour l'IA (maximiser les pions retournés)
def ai_best_move(board, player):
    moves = get_valid_moves(board, player)
    if not moves:
        return None
    
    best_move = max(moves, key=lambda move: len(get_flipped_cells(board, move[0], move[1], player)))
    return best_move

# Fonction pour retourner les pions capturés pour un mouvement donné
def get_flipped_cells(board, row, col, player):
    flipped_cells = []
    opponent = 'white' if player == 'black' else 'black'

    for dx, dy in DIRECTIONS:
        x, y = row + dx, col + dy
        flipped = []

        while 0 <= x < 8 and 0 <= y < 8 and board[x, y] == opponent:
            flipped.append((x, y))
            x += dx
            y += dy

        if flipped and 0 <= x < 8 and 0 <= y < 8 and board[x, y] == player:
            flipped_cells.extend(flipped)

    return flipped_cells

# Route pour démarrer la partie
@app.route("/start", methods=["GET"])
def start_game():
    global board
    board = init_board()
    return jsonify({"message": "Game started", "board": board.tolist()})

# Gestion du mouvement d'un joueur humain
@socketio.on("player_move")
def handle_player_move(data):
    global board
    row, col = data["row"], data["col"]
    player = data["player"]

    if is_valid_move(board, row, col, player):
        board = apply_move(board, row, col, player)
        socketio.emit("update_board", {"board": board.tolist(), "current_player": "white" if player == "black" else "black"})
    else:
        socketio.emit("invalid_move", {"message": "Invalid move"})

# Gestion du mouvement de l'IA
@socketio.on("request_ai_move")
def handle_ai_move():
    global board
    ai_player = "white"
    
    move = ai_best_move(board, ai_player)
    if move:
        row, col = move
        board = apply_move(board, row, col, ai_player)
        socketio.emit("update_board", {"board": board.tolist(), "current_player": "black"})
    else:
        socketio.emit("no_valid_moves", {"message": "AI has no valid moves"})

# Lancer le serveur Flask
if __name__ == "__main__":
    board = init_board()
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
