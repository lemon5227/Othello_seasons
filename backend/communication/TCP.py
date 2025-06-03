import socket

PORT = 4321
BUFFER_SIZE = 1024

def ask_role():
    role = input("enter 'server' or 'client'").strip()
    return role

def start_connection(our_ip, opponent_ip, role):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    if role == "server":
        s.bind((our_ip, PORT))
        s.listen(1)

        conn, addr = s.accept()
        print ("Connection address:", addr)
        return conn
    elif role == "client":
        s.connect((opponent_ip, PORT))
        print("[CLIENT] connected to the server")
        return s
    else:
        raise ValueError("not correct format: enter 'server' or 'client'")

def string_to_move(move_str):
    # convert string to tuple
    if move_str and len(move_str) >= 2:
        return (move_str[0], int(move_str[1:]))
    return None

def move_to_string(move):
    # convert tuple to string
    if move and isinstance(move, tuple):
        return (f"{move[0]}{move[1]}")
    return None


def message_op_to_interface(message_opponent):
    try:
        split_message = message_opponent.strip().split("|")
        code = int(split_message[0])
        move_str = split_message[1] if len(split_message) > 1 else None
        player = split_message[2] if len(split_message) > 2 else None
        move = string_to_move(move_str)
        return move, player, code
    except Exception:
        print("cannot analyse the message")
        return -5,None, None #message misunderstood/incorrect format

def build_message(code, move, player):
    split_message = [str(code)]
    move_str = move_to_string(move)
    if move_str:
        split_message.append(move_str)
    if player:
        split_message.append(player)
    return "|".join(split_message)

def send_message(sock, code, move=None, player=None):
    msg = build_message(code, move, player)
    sock.sendall(msg.encode())
    print(f"[SENT] {msg}")

def receive_message(sock):
    data = sock.recv(BUFFER_SIZE).decode()
    print(f"[RECEIVED] {data}")
    return message_op_to_interface(data)