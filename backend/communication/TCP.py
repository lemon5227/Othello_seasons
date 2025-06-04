import socket

PORT = 4321
BUFFER_SIZE = 1024

def start_connection(role, SERVER_IP_ADDRESS=None):
    """
    启动TCP连接
    :param role: 'server'或'client'
    :param SERVER_IP_ADDRESS: 服务器IP地址（仅客户端需要）
    :return: socket对象
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        if role == 'server':
            # 服务器模式
            sock.bind(('0.0.0.0', PORT))
            sock.listen(1)
            print(f"[TCP SERVER] Waiting for connection on port {PORT}...")
            conn, addr = sock.accept()
            print(f"[TCP SERVER] Client connected from: {addr[0]}")
            return conn
            
        elif role == 'client' and SERVER_IP_ADDRESS:
            # 客户端模式
            print(f"[CLIENT] Connecting to server at {SERVER_IP_ADDRESS}:{PORT}")
            sock.connect((SERVER_IP_ADDRESS, PORT))
            print(f"[CLIENT] Connection established")
            return sock
            
    except Exception as e:
        print(f"Error starting connection: {str(e)}")
        return None

def build_message(code, move_str=None, player_char=None):
    """
    构建符合协议的消息格式
    :param code: 协议代码
    :param move_str: 移动字符串 (e.g., "C3")
    :param player_char: 玩家标识 ('B'或'W')
    :return: 格式化后的消息字符串
    """
    parts = [str(code)]
    
    if move_str is not None:
        parts.append(move_str)
        
    if player_char is not None:
        parts.append(player_char)
        
    return "|".join(parts)

def send_message(sock, code, move_str=None, player_char=None):
    """
    发送消息
    :param sock: socket对象
    :param code: 协议代码
    :param move_str: 移动字符串
    :param player_char: 玩家标识
    """
    try:
        msg = build_message(code, move_str, player_char)
        print(f"[SENT] {msg}")
        sock.sendall(msg.encode('utf-8'))
    except Exception as e:
        print(f"Error sending message: {str(e)}")

def receive_message(sock):
    """
    接收原始消息
    :param sock: socket对象
    :return: 原始消息字符串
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