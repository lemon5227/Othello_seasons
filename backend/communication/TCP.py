import socket

PORT = 4321
BUFFER_SIZE = 1024

def start_connection(role, SERVER_IP_ADDRESS=None):
    """
    Start TCP connection
    :param role: 'server' or 'client'
    :param SERVER_IP_ADDRESS: Server IP address (only needed for client)
    :return: socket object
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
          if role == 'server':
            # Server mode
            sock.bind(('0.0.0.0', PORT))
            sock.listen(1)
            print(f"[TCP SERVER] Waiting for connection on port {PORT}...")
            conn, addr = sock.accept()
            print(f"[TCP SERVER] Client connected from: {addr[0]}")
            return conn
            
        elif role == 'client' and SERVER_IP_ADDRESS:
            # Client mode
            print(f"[CLIENT] Connecting to server at {SERVER_IP_ADDRESS}:{PORT}")
            sock.connect((SERVER_IP_ADDRESS, PORT))
            print(f"[CLIENT] Connection established")
            return sock
            
    except Exception as e:
        print(f"Error starting connection: {str(e)}")
        return None

def build_message(code, move_str=None, player_char=None):
    """
    Build protocol compliant message format
    :param code: Protocol code
    :param move_str: Move string (e.g., "C3")
    :param player_char: Player identifier ('B' or 'W')
    :return: Formatted message string
    """
    parts = [str(code)]
    
    if move_str is not None:
        parts.append(move_str)
        
    if player_char is not None:
        parts.append(player_char)
        
    return "|".join(parts)

def send_message(sock, code, move_str=None, player_char=None):
    """
    Send message
    :param sock: socket object
    :param code: Protocol code
    :param move_str: Move string
    :param player_char: Player identifier
    """
    try:
        msg = build_message(code, move_str, player_char)
        print(f"[SENT] {msg}")
        sock.sendall(msg.encode('utf-8'))
    except Exception as e:
        print(f"Error sending message: {str(e)}")

def receive_message(sock):
    """
    Receive raw message
    :param sock: socket object
    :return: Raw message string
    """
    try:
        data = sock.recv(BUFFER_SIZE)
        if not data:
            return None
            
        msg = data.decode('utf-8').strip()
        print(f"[RECEIVED] {msg}")
        return msg
        
    except Exception as e:
        print(f"Error receiving message: {str(e)}")
        return None