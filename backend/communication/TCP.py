import socket
import json

# ---------fonctions IA_ML.py intégrées---------

def initialize_board():
    board = [[' ' for _ in range(8)] for _ in range(8)]
    board[3][3] = 'W'
    board[3][4] = 'B'
    board[4][3] = 'B'
    board[4][4] = 'W'
    return board

def is_valid_move(board, row, col, player):
    if board[row][col] != ' ':
        return False
    opponent = 'B' if player == 'W' else 'W'
    directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1),
                  (0, 1), (1, -1), (1, 0), (1, 1)]
    for dr, dc in directions:
        r, c = row + dr, col + dc
        has_opponent = False
        while 0 <= r < 8 and 0 <= c < 8 and board[r][c] == opponent:
            r += dr
            c += dc
            has_opponent = True
        if has_opponent and 0 <= r < 8 and 0 <= c < 8 and board[r][c] == player:
            return True
    return False

def get_valid_moves(board, player):
    return [(r, c) for r in range(8) for c in range(8) if is_valid_move(board, r, c, player)]

def apply_move(board, row, col, player):
    if not is_valid_move(board, row, col, player):
        return False
    board[row][col] = player
    opponent = 'B' if player == 'W' else 'W'
    directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1),
                  (0, 1), (1, -1), (1, 0), (1, 1)]
    for dr, dc in directions:
        r, c = row + dr, col + dc
        flips = []
        while 0 <= r < 8 and 0 <= c < 8 and board[r][c] == opponent:
            flips.append((r, c))
            r += dr
            c += dc
        if flips and 0 <= r < 8 and 0 <= c < 8 and board[r][c] == player:
            for fr, fc in flips:
                board[fr][fc] = player
    return True

def serialize_buffer(buffer):
    return ";".join([f"{move},{player}" for move, player in buffer])

# ---------fin fonctions IA_ML.py---------

TCP_IP = '127.0.0.1'
TCP_PORT = 4321
BUFFER_SIZE = 4096

codes = {
    0: "Initialiser le plateau",
    1: "Jouer un coup",
    2: "Fin du jeu",
    3: "Abandonner la partie",
    4: "Proposer une égalité",
    5: "Demander annulation dernier coup",
    6: "Répondre à une demande (égalité ou annulation)",
    -1: "OK (Action réussie)",
    -2: "Erreur interne",
    -3: "Coup illégal",
    -4: "Temps écoulé",
    -5: "Message mal compris"
}

def envoyer_message(sock, header, body_parts=None):
    if body_parts is None:
        message = f"{header}"
    else:
        formatted_body = []
        for part in body_parts:
            if isinstance(part, (list, dict)):
                formatted_body.append(json.dumps(part))
            else:
                formatted_body.append(str(part))
        message = f"{header}|" + "|".join(formatted_body)
    sock.send(message.encode('utf-8'))
    print(f"[ENVOYÉ] {message}")

def recevoir_message(sock, timeout=60):
    sock.settimeout(timeout)
    try:
        data = sock.recv(BUFFER_SIZE)
        if not data:
            return None, []
        message = data.decode('utf-8')
        parts = message.split("|")
        header = int(parts[0])
        body = parts[1:] if len(parts) > 1 else []
        return header, body
    except socket.timeout:
        print("[TIMEOUT] Aucun message reçu après 60 secondes")
        return None, []

def envoyer_avec_timeout(sock, code, body):
    envoyer_message(sock, code, body)
    h, b = recevoir_message(sock)
    if h is None:
        print("Aucune réponse, renvoi du coup...")
        envoyer_message(sock, code, body)
        h, b = recevoir_message(sock)
    print(f"[RÉPONSE] {h}|{'|'.join(b)}")

def start_server():
    print("[MODE SERVEUR] (joueur B)")
    player = "B"
    board = initialize_board()
    buffer = []

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((TCP_IP, TCP_PORT))
    s.listen(1)
    print(f"Serveur en écoute sur {TCP_IP}:{TCP_PORT}")
    conn, addr = s.accept()
    print("Connexion établie avec :", addr)

    while True:
        try:
            print("\n[Attente d'un message du client...]")
            header, body = recevoir_message(conn)
            if header is None:
                continue
            print(f"[REÇU] {header}|{'|'.join(body)}")

            if header == 0:
                board = initialize_board()
                buffer = []
                envoyer_message(conn, -1, [board])

            elif header == 1 and len(body) >= 4:
                move = body[0]
                row, col = int(move[1]) - 1, ord(move[0].upper()) - 65
                player = body[3]
                valid = apply_move(board, row, col, player)

                if not valid:
                    envoyer_message(conn, -3)
                    continue

                buffer.append((move, player))
                envoyer_message(conn, -1, [move, board, serialize_buffer(buffer), player])

            while True:
                valid_moves = get_valid_moves(board, "B")
                if not valid_moves:
                    print("Aucun coup possible. Vous passez votre tour.")
                    break
                print("Coups valides :", [f"{chr(c+65)}{r+1}" for r, c in valid_moves])
                play = input("Entrer le coup ou 'pass' : ").strip()
                if play == "pass":
                    break
                row, col = int(play[1]) - 1, ord(play[0].upper()) - 65
                if not apply_move(board, row, col, "B"):
                    print("Coup invalide, réessayez.")
                    continue
                buffer.append((play, "B"))
                envoyer_avec_timeout(conn, 1, [play, board, serialize_buffer(buffer), "B"])
                break

        except KeyboardInterrupt:
            print("\n[SERVEUR] Fermeture")
            break
        except Exception as e:
            print("Erreur :", e)

    conn.close()
    s.close()

def start_client():
    player = "W"
    board = initialize_board()
    buffer = []

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect((TCP_IP, TCP_PORT))
    except ConnectionRefusedError:
        print("Connexion refusée : le serveur n'est pas prêt")
        return

    while True:
        try:
            while True:
                valid_moves = get_valid_moves(board, "W")
                if not valid_moves:
                    print("Aucun coup possible. Passez votre tour")
                    break
                print("Coups valides :", [f"{chr(c+65)}{r+1}" for r, c in valid_moves])
                play = input("Entrer le coup ou 'init' : ").strip()
                if play == "init":
                    envoyer_avec_timeout(s, 0, [])
                    break
                if play == "pass":
                    break
                row, col = int(play[1]) - 1, ord(play[0].upper()) - 65
                if not apply_move(board, row, col, "W"):
                    print("Coup invalide")
                    continue
                buffer.append((play, "W"))
                envoyer_avec_timeout(s, 1, [play, board, serialize_buffer(buffer), "W"])
                break

            print("\n[Client] En attente du serveur...")
            h, b = recevoir_message(s)
            if h == -3:
                print("Le serveur indique que le coup est illégal")
            elif h == -1:
                print("Coup accepté. Nouveau plateau reçu")
            elif h == 1:
                print("Le serveur a joué un coup :", b[0])
                board = json.loads(b[1])
                buffer = [(entry.split(",")[0], entry.split(",")[1]) for entry in b[2].split(";") if "," in entry]

        except KeyboardInterrupt:
            print("\n[CLIENT] Fermeture")
            break
        except Exception as e:
            print("Erreur :", e)

    s.close()

if __name__ == "__main__":
    mode = input("Lancer en mode 's' (serveur) ou 'c' (client) ? ").strip().lower()

    if mode == "s":
        start_server()
    elif mode == "c":
        start_client()
    else:
        print("Mode invalide: tape 's' ou 'c'")