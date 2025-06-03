from flask import Flask, jsonify, request
from flask_socketio import SocketIO
import numpy as np
import random
import threading
from game_logic.IA import get_ai_move_from_json
from audio_processing.voice_recognition import take_command
from flask_cors import CORS
from communication.TCP import start_connection, build_message, receive_message, send_message
import socket
import select
import time
import threading

# 协议常量定义（根据通信文档）
PROTOCOL_CODES = {
    "INIT": 0,
    "MOVE": 1,
    "END_GAME": 2,
    "RESIGN": 3,
    "TIMEOUT": 4,
    "OK": -1,
    "ERROR_INTERNAL": -2,
    "ERROR_ILLEGAL_MOVE": -3,
    "ERROR_INVALID_FORMAT": -5,
    "ERROR_MOVE_LOST": -6,
    "ERROR_GAME_ABORTED": -7
}

# Initialize Flask and WebSocket
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global variables for TCP connections and game sessions
tcp_connections = {}  # {opponent IP: socket connection}
game_sessions = {}    # {socket.id: {opponent_ip: "x.x.x.x", role: "server|client"}}
tcp_server = None
tcp_server_thread = None
server_running = False
PORT = 4321
BUFFER_SIZE = 1024

# === 1️⃣ Handle speech input from the frontend ===
@app.route('/speech/move', methods=['POST'])
def handle_speech_request():
    """Handle voice command recognition request"""
    result = take_command()
    
    if result["success"]:
        try:
            # Parse command like "A3" to (row, col)
            col = ord(result["command"][0].upper()) - ord('A')
            row = int(result["command"][1]) - 1
            return jsonify({
                "valid": True,
                "position": {"row": row, "col": col},
                "raw": result["command"]
            })
        except Exception as e:
            return jsonify({
                "valid": False,
                "error": f"Coordinate conversion failed: {str(e)}"
            }),400
    else:
        return jsonify({
            "valid": False,
            "error": result["error"]
        }),400

# === 2️⃣ Handle AI move request ===
@app.route('/ai/move', methods=['POST','OPTIONS'])
def handle_ai_move_http():
    """
    Handle HTTP request for AI move
    """
    if request.method == 'OPTIONS':
        return jsonify({"message": "CORS preflight passed"}), 200
    data = request.json  # Get JSON data from POST request
    move = get_ai_move_from_json(data)
    if move:
        row, col = move
        return jsonify({"row": row, "col": col})
    else:
        return jsonify({"row": None, "col": None}), 400  # Bad Request if no move

# ======= Helper Functions =======
def get_local_ip():
    """获取树莓派的本地IP地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except:
        return "127.0.0.1"

def convert_move_to_protocol(row, col):
    """将坐标转换为协议格式 (e.g., (0,0) -> 'A1')"""
    col_char = chr(col + ord('A'))
    return f"{col_char}{row + 1}"

def parse_protocol_move(move_str):
    """将协议格式转换回坐标 (e.g., 'A1' -> (0,0))"""
    try:
        col_char = move_str[0].upper()
        row_num = int(move_str[1:])
        col = ord(col_char) - ord('A')
        row = row_num - 1
        return row, col
    except Exception:
        return None, None

# ======= TCP Server Functions =======
def start_tcp_server():
    """启动TCP服务器"""
    global tcp_server, server_running
    
    if server_running:
        print("TCP server already running")
        return
    
    try:
        # 创建服务器套接字
        tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        tcp_server.bind(('0.0.0.0', PORT))
        tcp_server.listen(1)
        server_running = True
        
        # 获取服务器IP
        server_ip = get_local_ip()
        print(f"[TCP SERVER] Server started at {server_ip}:{PORT}")
        
        # 通知所有客户端服务器已启动
        socketio.emit('server_started', {'ip': server_ip})
        
        # 等待客户端连接
        print(f"[TCP SERVER] Waiting for client connection...")
        client_socket, client_addr = tcp_server.accept()
        print(f"[TCP SERVER] Client connected from: {client_addr[0]}")
        
        # 存储客户端连接
        tcp_connections[client_addr[0]] = client_socket
        
        # 通知前端客户端已连接
        socketio.emit('client_connected', {'client_ip': client_addr[0]})
        
        # 设置游戏状态
        socketio.emit('connection_established', {'server_ip': server_ip})
        
    except Exception as e:
        print(f"[TCP SERVER] Error: {str(e)}")
        socketio.emit('server_error', {'message': str(e)})
    finally:
        if tcp_server:
            tcp_server.close()
        server_running = False

def stop_tcp_server():
    """停止TCP服务器"""
    global server_running
    server_running = False
    print("[TCP SERVER] Server stopped")

# ======= TCP Listener Thread =======
def tcp_listener_thread():
    """后台线程：监听来自对手树莓派的消息"""
    while True:
        sockets = list(tcp_connections.values())
        if not sockets:
            time.sleep(0.5)
            continue
            
        readable, _, _ = select.select(sockets, [], [], 0.5)
        for sock in readable:
            opponent_ip = None
            for ip, conn in tcp_connections.items():
                if conn == sock:
                    opponent_ip = ip
                    break
            
            if not opponent_ip:
                continue
                
            try:
                # 接收并解析消息
                move, player_char, code = receive_message(sock)
                print(f"Received from {opponent_ip}: code={code}, move={move}, player={player_char}")
                
                # 处理不同类型的消息
                if code == PROTOCOL_CODES["MOVE"]:  # 移动消息
                    # 转换移动格式和玩家表示
                    row, col = parse_protocol_move(move)
                    player = 'black' if player_char == 'B' else 'white'
                    
                    # 找到对应会话并转发消息
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('opponent_move', {
                                'opponent_ip': opponent_ip,
                                'row': row,
                                'col': col,
                                'player': player
                            }, room=sid)
                            break
                
                elif code == PROTOCOL_CODES["INIT"]:  # 初始化消息
                    print(f"Received INIT from {opponent_ip}")
                    # 通知服务器端用户进行第一步移动
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip and session.get('role') == 'server':
                            # 通知前端游戏已准备，用户可以进行第一步
                            socketio.emit('game_ready', {
                                'message': 'Game started. Please make your first move as black.',
                                'player': 'black'
                            }, room=sid)
                            break
                
                elif code == PROTOCOL_CODES["END_GAME"]:  # 游戏结束
                    winner = 'black' if move == 'B' else 'white'
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('game_over', {'winner': winner}, room=sid)
                            # 清理连接
                            del game_sessions[sid]
                            del tcp_connections[opponent_ip]
                            sock.close()
                            break
                
                elif code == PROTOCOL_CODES["RESIGN"]:  # 认输
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('opponent_resigned', {}, room=sid)
                            # 清理连接
                            del game_sessions[sid]
                            del tcp_connections[opponent_ip]
                            sock.close()
                            break
                
            except Exception as e:
                print(f"Error processing message from {opponent_ip}: {str(e)}")
                # 清理断开连接的客户端
                if opponent_ip in tcp_connections:
                    del tcp_connections[opponent_ip]
                    sock.close()
                
                # 从游戏会话中移除
                for sid in list(game_sessions.keys()):
                    if game_sessions.get(sid, {}).get('opponent_ip') == opponent_ip:
                        del game_sessions[sid]
        
        time.sleep(0.1)

# Start TCP listener thread
threading.Thread(target=tcp_listener_thread, daemon=True).start()

# ======= SocketIO Event Handlers =======
@socketio.on('connect')
def handle_connect():
    """处理新客户端连接"""
    sid = request.sid
    print(f"Client connected: {sid}")
    # 发送本地IP给前端
    socketio.emit('local_ip', {'ip': get_local_ip()}, room=sid)

@socketio.on('disconnect')
def handle_disconnect():
    """处理客户端断开连接"""
    sid = request.sid
    print(f"Client disconnected: {sid}")
    
    # 清理断开连接的会话
    if sid in game_sessions:
        opponent_ip = game_sessions[sid].get('opponent_ip')
        if opponent_ip and opponent_ip in tcp_connections:
            try:
                tcp_connections[opponent_ip].close()
            except:
                pass
            del tcp_connections[opponent_ip]
        del game_sessions[sid]
    
    # 如果服务器正在运行，停止它
    if server_running:
        stop_tcp_server()

@socketio.on('start_server')
def handle_start_server():
    """处理启动服务器请求"""
    print("Received start server command")
    # 在新线程中启动TCP服务器
    server_thread = threading.Thread(target=start_tcp_server)
    server_thread.daemon = True
    server_thread.start()

@socketio.on('stop_server')
def handle_stop_server():
    """处理停止服务器请求"""
    print("Received stop server command")
    stop_tcp_server()

# 添加缺失的关键事件处理器
@socketio.on('set_game_session')
def handle_set_game_session(data):
    """设置游戏会话（角色和对手）"""
    sid = request.sid
    role = data.get('role')
    opponent_ip = data.get('opponent_ip')
    
    print(f"Setting game session: sid={sid}, role={role}, opponent={opponent_ip}")
    
    if not role:
        print("Error: Missing role")
        return
    
    if role == 'server' and not opponent_ip:
        # 服务器模式，等待客户端连接
        game_sessions[sid] = {'role': role, 'opponent_ip': None}
        socketio.emit('connection_waiting', {}, room=sid)
        return
    
    if role == 'client' and not opponent_ip:
        print("Error: Client role requires opponent IP")
        socketio.emit('connection_failed', {
            'message': "Client role requires opponent IP"
        }, room=sid)
        return
    
    try:
        # 建立连接
        sock = start_connection(role, SERVER_IP_ADDRESS=opponent_ip)
        if sock:
            tcp_connections[opponent_ip] = sock
            game_sessions[sid] = {'role': role, 'opponent_ip': opponent_ip}
            
            # 客户端发送初始化消息
            if role == 'client':
                send_message(sock, PROTOCOL_CODES["INIT"])
                print(f"Sent INIT message to {opponent_ip}")
                # 通知前端用户是白棋
                socketio.emit('set_player_color', {'color': 'white'}, room=sid)
            else:  # 服务器端
                # 通知前端用户是黑棋
                socketio.emit('set_player_color', {'color': 'black'}, room=sid)
            
            socketio.emit('connection_established', {'server_ip': opponent_ip}, room=sid)
            print(f"Connection established: {sid} -> {opponent_ip}")
        else:
            socketio.emit('connection_failed', {
                'message': f"Failed to connect to opponent {opponent_ip}, please verify IP address"
            }, room=sid)
    except Exception as e:
        print(f"Error connecting to opponent: {str(e)}")
        socketio.emit('connection_failed', {
            'message': f"Connection error: {str(e)}"
        }, room=sid)

@socketio.on('accept_client_connection')
def handle_accept_connection(data):
    """服务器接受客户端连接"""
    sid = request.sid
    opponent_ip = data.get('opponent_ip')
    
    if not opponent_ip:
        print("Error: Missing opponent IP")
        return
    
    try:
        # 建立连接
        sock = start_connection('server', SERVER_IP_ADDRESS=opponent_ip)
        if sock:
            tcp_connections[opponent_ip] = sock
            # 更新会话
            if sid in game_sessions:
                game_sessions[sid]['opponent_ip'] = opponent_ip
            else:
                game_sessions[sid] = {'role': 'server', 'opponent_ip': opponent_ip}
            
            # 通知前端用户是黑棋
            socketio.emit('set_player_color', {'color': 'black'}, room=sid)
            
            socketio.emit('connection_established', {'server_ip': get_local_ip()}, room=sid)
            print(f"Client connection accepted: {sid} -> {opponent_ip}")
        else:
            socketio.emit('connection_failed', {
                'message': f"Failed to accept connection from {opponent_ip}"
            }, room=sid)
    except Exception as e:
        print(f"Error accepting connection: {str(e)}")
        socketio.emit('connection_failed', {
            'message': f"Connection error: {str(e)}"
        }, room=sid)

@socketio.on('send_move')
def handle_send_move(data):
    """处理前端发送的移动"""
    sid = request.sid
    if sid not in game_sessions:
        print(f"Error: No game session for sid={sid}")
        return
    
    session = game_sessions[sid]
    opponent_ip = session.get('opponent_ip')
    if not opponent_ip or opponent_ip not in tcp_connections:
        print(f"Error: Not connected to opponent for sid={sid}")
        return
    
    # 获取移动数据
    row = data.get('row')
    col = data.get('col')
    player = data.get('player')  # 'black' or 'white'
    
    try:
        sock = tcp_connections[opponent_ip]
        
        # 转换为协议格式
        move_str = convert_move_to_protocol(row, col)
        player_char = 'B' if player == 'black' else 'W'
        
        # 发送移动消息
        send_message(sock, PROTOCOL_CODES["MOVE"], move_str, player_char)
        print(f"Sent MOVE to {opponent_ip}: {move_str} ({player_char})")
        
        # 特殊处理：如果是服务器的第一步移动，通知游戏开始
        if player == 'black' and game_sessions[sid]['role'] == 'server' and data.get('is_first_move'):
            socketio.emit('game_started', {'player': 'black'}, room=sid)
        
    except Exception as e:
        print(f"Error sending move: {str(e)}")

@socketio.on('game_started')
def handle_game_started(data):
    """处理游戏开始通知"""
    sid = request.sid
    print(f"Game started with player: {data['player']}")
    socketio.emit('game_started', data, room=sid)

@socketio.on('send_game_over')
def handle_send_game_over(data):
    """处理游戏结束"""
    sid = request.sid
    if sid not in game_sessions:
        return
    
    session = game_sessions[sid]
    opponent_ip = session.get('opponent_ip')
    if not opponent_ip or opponent_ip not in tcp_connections:
        return
    
    try:
        sock = tcp_connections[opponent_ip]
        
        # 获取赢家
        winner = data.get('winner')
        winner_char = 'B' if winner == 'black' else 'W' if winner == 'white' else 'NONE'
        
        # 发送游戏结束消息
        send_message(sock, PROTOCOL_CODES["END_GAME"], winner_char)
        print(f"Sent END_GAME to {opponent_ip}: winner={winner_char}")
        
        # 清理连接
        del tcp_connections[opponent_ip]
        del game_sessions[sid]
        sock.close()
        
    except Exception as e:
        print(f"Error sending game over: {str(e)}")

@socketio.on('send_reset')
def handle_send_reset(data):
    """处理重置游戏请求"""
    sid = request.sid
    print(f"Received reset game request from {sid}")
    socketio.emit('opponent_reset', {}, room=sid)

@socketio.on('send_resign')
def handle_send_resign():
    """处理认输"""
    sid = request.sid
    if sid not in game_sessions:
        return
    
    session = game_sessions[sid]
    opponent_ip = session.get('opponent_ip')
    if not opponent_ip or opponent_ip not in tcp_connections:
        return
    
    try:
        sock = tcp_connections[opponent_ip]
        
        # 发送认输消息
        send_message(sock, PROTOCOL_CODES["RESIGN"])
        print(f"Sent RESIGN to {opponent_ip}")
        
        # 清理连接
        del tcp_connections[opponent_ip]
        del game_sessions[sid]
        sock.close()
        
    except Exception as e:
        print(f"Error sending resign: {str(e)}")

# ======= Start the Server =======
if __name__ == "__main__":
    print(f"Othello server started at {get_local_ip()}:5000")
    socketio.run(app, host="0.0.0.0", port=5001, debug=True, allow_unsafe_werkzeug=True)