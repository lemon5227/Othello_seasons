from flask import Flask, jsonify, request
from flask_socketio import SocketIO
import numpy as np
import random
import threading
from game_logic.IA import get_ai_move_from_json
from audio_processing.voice_recognition import take_command
from flask_cors import CORS
import socket
import select
import time
import logging
from communication.TCP import start_connection, send_message, receive_message  # 导入修改后的TCP模块方法

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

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
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', logger=True, engineio_logger=True)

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
    logger.info("Handling speech request")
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
            logger.error(f"Coordinate conversion failed: {str(e)}")
            return jsonify({
                "valid": False,
                "error": f"Coordinate conversion failed: {str(e)}"
            }), 400
    else:
        logger.error(f"Speech recognition error: {result['error']}")
        return jsonify({
            "valid": False,
            "error": result["error"]
        }), 400

# === 2️⃣ Handle AI move request ===
@app.route('/ai/move', methods=['POST','OPTIONS'])
def handle_ai_move_http():
    """
    Handle HTTP request for AI move
    """
    if request.method == 'OPTIONS':
        return jsonify({"message": "CORS preflight passed"}), 200
    
    logger.info("Handling AI move request")
    data = request.json
    move = get_ai_move_from_json(data)
    
    if move:
        row, col = move
        logger.info(f"AI move calculated: row={row}, col={col}")
        return jsonify({"row": row, "col": col})
    else:
        logger.warning("AI move calculation failed")
        return jsonify({"row": None, "col": None}), 400

# ======= Helper Functions =======
def get_local_ip():
    """Get Raspberry Pi's local IP address"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception as e:
        logger.error(f"Error getting local IP: {str(e)}")
        return "127.0.0.1"

# ======= TCP Listener Thread =======
def tcp_listener_thread():
    """Background thread: Listen for messages from the opponent Raspberry Pi"""
    logger.info("Starting TCP listener thread")
    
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
                # 接收原始消息
                raw_msg = receive_message(sock)
                if not raw_msg:
                    continue
                
                logger.info(f"[TCP] Raw message from {opponent_ip}: {raw_msg}")
                
                # 解析消息 (code|move|player)
                parts = raw_msg.split("|")
                if not parts:
                    logger.error(f"Empty message from {opponent_ip}")
                    continue
                    
                try:
                    code = int(parts[0])
                except ValueError:
                    logger.error(f"Invalid code in message from {opponent_ip}: {raw_msg}")
                    continue
                    
                move_str = parts[1] if len(parts) > 1 else None
                player_char = parts[2] if len(parts) > 2 else None
                
                # Handle different message types
                if code == PROTOCOL_CODES["MOVE"]:  # Move message
                    # 验证必要字段
                    if not move_str or not player_char:
                        logger.error(f"Invalid MOVE message from {opponent_ip}: missing fields")
                        continue
                    
                    # 解析移动坐标
                    try:
                        col_char = move_str[0].upper()
                        row_num = int(move_str[1:])
                        col = ord(col_char) - ord('A')
                        row = row_num - 1
                    except Exception as e:
                        logger.error(f"Error parsing move from {opponent_ip}: {str(e)}")
                        continue
                    
                    # 解析玩家标识
                    if player_char == 'B':
                        player = 'black'
                    elif player_char == 'W':
                        player = 'white'
                    else:
                        logger.error(f"Invalid player char from {opponent_ip}: {player_char}")
                        continue
                    
                    logger.info(f"[TCP] Processing MOVE from {opponent_ip}: row={row}, col={col}, player={player}")
                    
                    # 将移动转发给前端
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('opponent_move', {
                                'row': row,
                                'col': col,
                                'player': player
                            }, room=sid)
                            logger.info(f"Sent opponent_move event to sid: {sid}")
                            break
                
                elif code == PROTOCOL_CODES["INIT"]:  # Initialization message
                    logger.info(f"Received INIT from {opponent_ip}")
                    # 通知服务器端用户进行第一步移动
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip and session.get('role') == 'server':
                            socketio.emit('game_ready', {
                                'message': 'Game started. Please make your first move as black.',
                                'player': 'black'
                            }, room=sid)
                            break
                
                elif code == PROTOCOL_CODES["END_GAME"]:  # Game end
                    winner_char = move_str  # 在END_GAME消息中，move_str是赢家标识
                    winner = 'black' if winner_char == 'B' else 'white'
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('game_over', {'winner': winner}, room=sid)
                            # 清理连接
                            if opponent_ip in tcp_connections:
                                del tcp_connections[opponent_ip]
                            if sid in game_sessions:
                                del game_sessions[sid]
                            sock.close()
                            break
                
                elif code == PROTOCOL_CODES["RESIGN"]:  # Resignation
                    for sid, session in game_sessions.items():
                        if session.get('opponent_ip') == opponent_ip:
                            socketio.emit('opponent_resigned', {}, room=sid)
                            # 清理连接
                            if opponent_ip in tcp_connections:
                                del tcp_connections[opponent_ip]
                            if sid in game_sessions:
                                del game_sessions[sid]
                            sock.close()
                            break
                
            except Exception as e:
                logger.error(f"Error processing message from {opponent_ip}: {str(e)}")
                # 清理断开的连接
                if opponent_ip in tcp_connections:
                    del tcp_connections[opponent_ip]
                    try:
                        sock.close()
                    except:
                        pass
                
                # 从游戏会话中移除
                for sid in list(game_sessions.keys()):
                    if game_sessions.get(sid, {}).get('opponent_ip') == opponent_ip:
                        del game_sessions[sid]
        
        time.sleep(0.1)

# Start TCP listener thread
threading.Thread(target=tcp_listener_thread, daemon=True).start()

# ======= TCP Server Functions =======
def start_tcp_server():
    """Start TCP server"""
    global tcp_server, server_running
    
    if server_running:
        logger.info("TCP server already running")
        return
    
    try:
        # Create server socket
        tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        tcp_server.bind(('0.0.0.0', PORT))
        tcp_server.listen(1)
        server_running = True
        
        # Get server IP
        server_ip = get_local_ip()
        logger.info(f"[TCP SERVER] Server started at {server_ip}:{PORT}")
        
        # Notify all clients that the server has started
        socketio.emit('server_started', {'ip': server_ip})
        
        # Wait for client connection
        logger.info("[TCP SERVER] Waiting for client connection...")
        client_socket, client_addr = tcp_server.accept()
        logger.info(f"[TCP SERVER] Client connected from: {client_addr[0]}")
        
        # Store client connection
        tcp_connections[client_addr[0]] = client_socket
        
        # Notify frontend that a client has connected
        socketio.emit('client_connected', {'client_ip': client_addr[0]})
        
        # Set game state
        socketio.emit('connection_established', {'server_ip': server_ip})
        
    except Exception as e:
        logger.error(f"[TCP SERVER] Error: {str(e)}")
        socketio.emit('server_error', {'message': str(e)})
    finally:
        if tcp_server:
            tcp_server.close()
        server_running = False

def stop_tcp_server():
    """Stop TCP server"""
    global server_running
    server_running = False
    logger.info("[TCP SERVER] Server stopped")

# ======= SocketIO Event Handlers =======
@socketio.on('connect')
def handle_connect():
    """Handle new client connection"""
    sid = request.sid
    logger.info(f"Client connected: {sid}")
    # Send local IP to frontend
    socketio.emit('local_ip', {'ip': get_local_ip()}, room=sid)

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    sid = request.sid
    logger.info(f"Client disconnected: {sid}")
    
    # Clean up disconnected sessions
    if sid in game_sessions:
        opponent_ip = game_sessions[sid].get('opponent_ip')
        if opponent_ip and opponent_ip in tcp_connections:
            try:
                tcp_connections[opponent_ip].close()
            except:
                pass
            del tcp_connections[opponent_ip]
        del game_sessions[sid]
    
    # If server is running, stop it
    if server_running:
        stop_tcp_server()

@socketio.on('start_server')
def handle_start_server():
    """Handle start server request"""
    logger.info("Received start server command")
    # Start TCP server in a new thread
    server_thread = threading.Thread(target=start_tcp_server)
    server_thread.daemon = True
    server_thread.start()

@socketio.on('stop_server')
def handle_stop_server():
    """Handle stop server request"""
    logger.info("Received stop server command")
    stop_tcp_server()

@socketio.on('set_game_session')
def handle_set_game_session(data):
    """Set game session (role and opponent)"""
    sid = request.sid
    role = data.get('role')
    opponent_ip = data.get('opponent_ip')
    
    logger.info(f"Setting game session: sid={sid}, role={role}, opponent={opponent_ip}")
    
    if not role:
        logger.error("Error: Missing role")
        return
    
    if role == 'server' and not opponent_ip:
        # Server mode, waiting for client connection
        game_sessions[sid] = {'role': role, 'opponent_ip': None}
        socketio.emit('connection_waiting', {}, room=sid)
        return
    
    if role == 'client' and not opponent_ip:
        logger.error("Error: Client role requires opponent IP")
        socketio.emit('connection_failed', {
            'message': "Client role requires opponent IP"
        }, room=sid)
        return
    
    try:
        # Establish connection
        sock = start_connection(role, SERVER_IP_ADDRESS=opponent_ip)
        if sock:
            tcp_connections[opponent_ip] = sock
            game_sessions[sid] = {'role': role, 'opponent_ip': opponent_ip}
            
            # Client sends initialization message
            if role == 'client':
                send_message(sock, PROTOCOL_CODES["INIT"])
                logger.info(f"Sent INIT message to {opponent_ip}")
                # Notify frontend that the user is white
                socketio.emit('set_player_color', {'color': 'white'}, room=sid)
            else:  # Server side
                # Notify frontend that the user is black
                socketio.emit('set_player_color', {'color': 'black'}, room=sid)
            
            socketio.emit('connection_established', {'server_ip': opponent_ip}, room=sid)
            logger.info(f"Connection established: {sid} -> {opponent_ip}")
        else:
            logger.error(f"Failed to connect to opponent {opponent_ip}")
            socketio.emit('connection_failed', {
                'message': f"Failed to connect to opponent {opponent_ip}, please verify IP address"
            }, room=sid)
    except Exception as e:
        logger.error(f"Error connecting to opponent: {str(e)}")
        socketio.emit('connection_failed', {
            'message': f"Connection error: {str(e)}"
        }, room=sid)

@socketio.on('send_move')
def handle_send_move(data):
    sid = request.sid
    logger.info(f"[SEND_MOVE] Received move from {sid}: data={data}")
    
    if sid not in game_sessions:
        logger.error(f"Error: No game session for sid={sid}")
        return
    
    session = game_sessions[sid]
    opponent_ip = session.get('opponent_ip')
    role = session.get('role')  # 获取角色
    
    if not opponent_ip or opponent_ip not in tcp_connections:
        logger.error(f"Error: Not connected to opponent for sid={sid}")
        return
    
    # Get move data
    row = data.get('row')
    col = data.get('col')
    player = data.get('player')  # 'black' or 'white'
    
    try:
        sock = tcp_connections[opponent_ip]
        
        # 角色验证和移动转换
        if role == 'server' and player == 'black':
            # 服务器发送黑子移动
            col_char = chr(col + ord('A'))
            move_str = f"{col_char}{row + 1}"
            logger.info(f"Server (black) sending move: {move_str}")
            send_message(sock, PROTOCOL_CODES["MOVE"], move_str, 'B')
        
        elif role == 'client' and player == 'white':
            # 客户端发送白子移动
            col_char = chr(col + ord('A'))
            move_str = f"{col_char}{row + 1}"
            logger.info(f"Client (white) sending move: {move_str}")
            send_message(sock, PROTOCOL_CODES["MOVE"], move_str, 'W')
        
        else:
            logger.error(f"Invalid move: role={role}, player={player}")
            return
    except Exception as e:
        logger.error(f"Error sending move: {str(e)}")


@socketio.on('game_started')
def handle_game_started(data):
    """处理游戏开始通知"""
    sid = request.sid
    logger.info(f"Game started with player: {data['player']}")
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
        logger.info(f"Sent END_GAME to {opponent_ip}: winner={winner_char}")
        
        # 清理连接
        del tcp_connections[opponent_ip]
        del game_sessions[sid]
        sock.close()
        
    except Exception as e:
        logger.error(f"Error sending game over: {str(e)}")

@socketio.on('send_reset')
def handle_send_reset(data):
    """处理重置游戏请求"""
    sid = request.sid
    logger.info(f"Received reset game request from {sid}")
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
        logger.info(f"Sent RESIGN to {opponent_ip}")
        
        # 清理连接
        del tcp_connections[opponent_ip]
        del game_sessions[sid]
        sock.close()
        
    except Exception as e:
        logger.error(f"Error sending resign: {str(e)}")

# ======= Start the Server =======
if __name__ == "__main__":
    logger.info(f"Othello server started at {get_local_ip()}:5000")
    socketio.run(app, host="0.0.0.0", port=5001, debug=True, allow_unsafe_werkzeug=True)