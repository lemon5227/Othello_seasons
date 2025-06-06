from datetime import datetime
from flask import Flask, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import socket
import logging
import threading
import time
import os
import json
import select

# Import custom modules
from audio_processing.voice_recognition import take_command
from game_logic.IA import get_ai_move_from_json

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Protocol constants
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

# Network configuration
PORT = 4321
BUFFER_SIZE = 1024

# Global state
game_sessions = {}    # {socket.id: {role: "server|client", opponent_ip: "x.x.x.x", player_color: "black|white"}}
tcp_connections = {}  # {socket.id: socket connection}
active_connections = {}  # {socket.id: connection_time}
connection_lock = threading.Lock()

# 创建Flask应用
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# ======== HTTP路由部分 ========

@app.route('/speech/move', methods=['POST'])
def handle_speech_request():
    """Handle speech movement recognition request"""
    logger.info("Handling speech request")
    try:
        # 调用语音识别模块
        result = take_command()
        
        if result["success"]:
            try:
                # 将类似 "C4" 的命令转换为 (row, col)
                command = result["command"].strip().upper()
                if len(command) != 2 or not command[0].isalpha() or not command[1].isdigit():
                    raise ValueError("Invalid command format")
                
                col = ord(command[0]) - ord('A')
                row = int(command[1]) - 1
                
                if not (0 <= row < 8 and 0 <= col < 8):
                    raise ValueError("Position out of bounds")
                
                return jsonify({
                    "valid": True,
                    "position": {"row": row, "col": col},
                    "raw": command
                })
            except Exception as e:
                logger.error(f"Command processing failed: {str(e)}")
                return jsonify({
                    "valid": False,
                    "error": f"Invalid command format: {str(e)}"
                }), 400
        else:
            logger.error(f"Speech recognition failed: {result.get('error', 'Unknown error')}")
            return jsonify({
                "valid": False,
                "error": result.get('error', 'Speech recognition failed')
            }), 400
    except Exception as e:
        logger.error(f"Speech processing error: {str(e)}")
        return jsonify({
            "valid": False,
            "error": f"Speech processing error: {str(e)}"
        }), 500

@app.route('/ai/move', methods=['POST','OPTIONS'])
def handle_ai_move_http():
    """Handle HTTP request for AI move"""
    if request.method == 'OPTIONS':
        return jsonify({"message": "CORS preflight passed"}), 200
    
    logger.info("Handling AI move request")
    try:
        data = request.json
        # 调用IA.py中的AI逻辑
        move = get_ai_move_from_json(data)
        
        if move:
            row, col = move
            logger.info(f"AI move calculated: row={row}, col={col}")
            return jsonify({"row": row, "col": col})
        else:
            logger.warning("AI move calculation failed")
            return jsonify({"row": None, "col": None}), 400
    except Exception as e:
        logger.error(f"AI move error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/health')
def health_check():
    return jsonify(status='OK', connections=len(active_connections))

@app.route('/api/local-ip')
def get_local_ip():
    """Get local IP address"""
    try:
        # Create a temporary socket to connect to external server without sending data
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))  # Google DNS server
        local_ip = sock.getsockname()[0]
        sock.close()
        return jsonify({'ip': local_ip})
    except Exception as e:
        logger.error(f"Error getting local IP: {str(e)}")
        return jsonify({'ip': '127.0.0.1'})

# ======== Online Battle Part (Socket.IO Events) ========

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
    Send protocol message
    :param sock: Socket object
    :param code: Protocol code
    :param move_str: Move string
    :param player_char: Player identifier
    """
    try:
        msg = build_message(code, move_str, player_char)
        logger.info(f"[SENT] {msg}")
        sock.sendall(msg.encode('utf-8'))
        return True
    except Exception as e:
        logger.error(f"Error sending message: {str(e)}")
        return False

def start_tcp_server():
    """Start TCP server listening thread"""
    def server_listener():
        logger.info("TCP server thread started")
        
        while True:
            try:
                # 创建服务器套接字
                server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                server_sock.bind(('0.0.0.0', PORT))
                server_sock.listen(5)
                logger.info(f"[TCP SERVER] Listening on port {PORT}")
                
                while True:
                    client_sock, client_addr = server_sock.accept()
                    client_ip = client_addr[0]
                    logger.info(f"[TCP SERVER] Client connected: {client_ip}")
                    
                    # Find server waiting for connection
                    found = False
                    for sid, session in game_sessions.items():
                        if session['role'] == 'server' and session.get('opponent_ip') is None:
                            # 保存连接
                            with connection_lock:
                                tcp_connections[sid] = client_sock
                                active_connections[sid] = datetime.now()
                                game_sessions[sid]['opponent_ip'] = client_ip
                            
                            # 通知前端
                            socketio.emit('client_connected', {
                                'client_ip': client_ip
                            }, room=sid)
                            
                            # 发送初始化确认
                            send_message(client_sock, PROTOCOL_CODES["INIT"])
                            found = True
                            break
                    
                    if not found:
                        logger.warning(f"No waiting server found for client {client_ip}")
                        try:
                            send_message(client_sock, PROTOCOL_CODES["ERROR_GAME_ABORTED"], 
                                        player_char='W')
                            client_sock.close()
                        except:
                            pass
                    
            except Exception as e:
                logger.error(f"Error in TCP server: {str(e)}")
                time.sleep(1)
            finally:
                try:
                    server_sock.close()
                except:
                    pass
    
    # 启动守护线程
    threading.Thread(target=server_listener, daemon=True).start()

def tcp_message_handler():
    """Handle all incoming TCP messages"""
    logger.info("TCP message handler started")
    
    while True:
        try:
            # Check all active connections
            with connection_lock:
                sockets_to_check = list(tcp_connections.values())
            
            if not sockets_to_check:
                time.sleep(0.1)
                continue
              # Check which sockets have data to read
            readable, _, _ = select.select(sockets_to_check, [], [], 0.1)
            
            for sock in readable:
                try:
                    data = sock.recv(BUFFER_SIZE)
                    if not data:  # Connection closed
                        continue
                    
                    msg = data.decode('utf-8').strip()
                    logger.info(f"[RECEIVED] {msg}")
                    
                    # Parse message
                    parts = msg.split('|')
                    if len(parts) < 1:
                        logger.warning(f"Invalid message format: {msg}")
                        continue
                    
                    # Find associated session
                    session_id = None
                    with connection_lock:
                        for sid, s_sock in tcp_connections.items():
                            if s_sock == sock:
                                session_id = sid
                                break
                    
                    if not session_id or session_id not in game_sessions:
                        logger.error(f"No session found for socket: {msg}")
                        continue
                    
                    session = game_sessions[session_id]
                    
                    try:
                        code = int(parts[0])
                    except ValueError:
                        logger.warning(f"Invalid code in message: {msg}")
                        continue
                    
                    # Handle INIT message
                    if code == PROTOCOL_CODES["INIT"]:
                        if len(parts) == 3:
                            player_char = parts[2]
                            color = 'black' if player_char == 'B' else 'white'
                            
                            # Set black pieces for server mode
                            if session['role'] == 'server':
                                session['player_color'] = 'black'
                                socketio.emit('set_player_color', {'color': 'black'}, room=session_id)
                                logger.info(f"Server session {session_id} set to black")
                                  # Notify frontend that connection is established
                            socketio.emit('connection_established', {
                                'server_ip': session.get('opponent_ip', '')
                            }, room=session_id)
                            logger.info(f"Connection established for session {session_id}")
                            
                    # 处理MOVE消息
                    elif code == PROTOCOL_CODES["MOVE"]:
                        if len(parts) >= 3:
                            position = parts[1]
                            player_char = parts[2]
                              # Convert to row-column coordinates (C3 -> row=2, col=2)
                            col_char = position[0].upper()
                            row_num = int(position[1])
                            col = ord(col_char) - 65  # A=0, B=1, etc.
                            row = row_num - 1  # 1-based to 0-based
                            
                            # Forward to frontend
                            socketio.emit('opponent_move', {
                                'row': row,
                                'col': col,
                                'player': 'black' if player_char == 'B' else 'white'
                            }, room=session_id)
                            logger.info(f"Forwarded move to frontend: row={row}, col={col}")
                    
                    # Handle game end
                    elif code == PROTOCOL_CODES["END_GAME"]:
                        socketio.emit('game_ended', {
                            'message': "Game ended by opponent"
                        }, room=session_id)
                        logger.info(f"Game ended by opponent: {session_id}")
                    
                    # Handle resignation
                    elif code == PROTOCOL_CODES["RESIGN"]:
                        socketio.emit('opponent_resigned', {
                            'message': "Opponent resigned"
                        }, room=session_id)
                        logger.info(f"Opponent resigned: {session_id}")
                    
                except Exception as e:
                    logger.error(f"Error processing message: {str(e)}")
                    continue
                    
        except Exception as e:
            logger.error(f"TCP message handler error: {str(e)}")
        
        time.sleep(0.1)

@socketio.on('connect')
def handle_connect():
    logger.info(f"Client connected: {request.sid}")

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    logger.info(f"Client disconnected: {sid}")
    
    with connection_lock:
        # 清理连接
        if sid in tcp_connections:
            try:
                tcp_connections[sid].close()
            except:
                pass
            del tcp_connections[sid]
            
        if sid in game_sessions:
            del game_sessions[sid]
            
        if sid in active_connections:
            del active_connections[sid]

@socketio.on('start_server')
def handle_start_server():
    """启动TCP服务器监听"""
    sid = request.sid
    logger.info(f"Starting TCP server for client: {sid}")
    
    # 创建服务器套接字
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_sock.bind(('0.0.0.0', PORT))
        server_sock.listen(1)
        logger.info(f"[TCP SERVER] Server listening on port {PORT}")
        
        # 获取本地IP并发送给前端
        local_ip = get_local_ip().json['ip']
        socketio.emit('local_ip', {'ip': local_ip}, room=sid)
        socketio.emit('server_started', {'ip': local_ip}, room=sid)
        
        # 等待客户端连接
        client_sock, addr = server_sock.accept()
        client_ip = addr[0]
        logger.info(f"[TCP SERVER] Client connected: {client_ip}")
        
        # 保存连接
        with connection_lock:
            tcp_connections[sid] = client_sock
            game_sessions[sid] = {
                'role': 'server',
                'opponent_ip': client_ip,
                'player_color': 'black'
            }
        
        # 通知前端
        socketio.emit('set_player_color', {'color': 'black'}, room=sid)
        socketio.emit('client_connected', {'client_ip': client_ip}, room=sid)
        
    except Exception as e:
        logger.error(f"Error starting server: {str(e)}")
        socketio.emit('server_error', {'message': str(e)}, room=sid)
    finally:
        server_sock.close()

@socketio.on('connect_to_server')
def handle_connect_to_server(data):
    """连接指定的服务器"""
    sid = request.sid
    server_ip = data.get('ip')
    
    if not server_ip:
        socketio.emit('connection_failed', {'message': "Missing server IP"}, room=sid)
        return
    
    try:
        logger.info(f"[CLIENT] Connecting to server at {server_ip}:{PORT}")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((server_ip, PORT))
        
        # 保存连接
        with connection_lock:
            tcp_connections[sid] = sock
            game_sessions[sid] = {
                'role': 'client',
                'opponent_ip': server_ip,
                'player_color': 'white'
            }
        
        # 通知前端
        socketio.emit('set_player_color', {'color': 'white'}, room=sid)
        socketio.emit('connection_established', {'server_ip': server_ip}, room=sid)
        
        # 发送初始化消息
        send_message(sock, PROTOCOL_CODES["INIT"])
        
    except Exception as e:
        logger.error(f"Error connecting to server: {str(e)}")
        socketio.emit('connection_failed', {'message': str(e)}, room=sid)

@socketio.on('send_move')
def handle_send_move(data):
    """处理从前端发起的移动请求"""
    sid = request.sid
    logger.info(f"Received move from frontend: sid={sid}, data={data}")
    
    # 获取会话
    if sid not in game_sessions:
        logger.error(f"Error: No game session for sid={sid}")
        return
        
    session = game_sessions[sid]
    
    # 获取TCP连接
    if sid not in tcp_connections:
        logger.error(f"Error: No TCP connection for sid={sid}")
        return
        
    sock = tcp_connections[sid]
    
    # 准备数据
    row = data['row']
    col = data['col']
    player_color = session['player_color']
    
    # 转换为协议格式 (C3, D4等)
    col_char = chr(65 + col)  # 0->A, 1->B, 2->C...
    move_str = f"{col_char}{row + 1}"  # 0-based row to 1-based
    player_char = 'B' if player_color == 'black' else 'W'
    
    # 发送移动消息
    if send_message(sock, PROTOCOL_CODES["MOVE"], move_str, player_char):
        logger.info(f"Sent MOVE to opponent: {move_str} ({player_char})")
    else:
        logger.error(f"Failed to send move")

@socketio.on('end_game')
def handle_end_game():
    """结束游戏"""
    sid = request.sid
    logger.info(f"Ending game for session: {sid}")
    
    if sid in tcp_connections:
        sock = tcp_connections[sid]
        session = game_sessions.get(sid, {})
        player_char = 'B' if session.get('player_color') == 'black' else 'W'
        send_message(sock, PROTOCOL_CODES["END_GAME"], player_char=player_char)
        
    # 清理连接
    with connection_lock:
        if sid in tcp_connections:
            try:
                tcp_connections[sid].close()
            except:
                pass
            del tcp_connections[sid]
            
        if sid in game_sessions:
            del game_sessions[sid]
            
        if sid in active_connections:
            del active_connections[sid]

@socketio.on('game_over')
def handle_game_over(data):
    """
    Handle game over event
    :param data: {winner: 'black'|'white'|'draw'}
    """
    sid = request.sid
    logger.info(f"Game over for session: {sid}, winner: {data.get('winner')}")
    
    if sid in tcp_connections:
        sock = tcp_connections[sid]
        session = game_sessions.get(sid, {})
          # Handle different winning scenarios
        if data.get('winner') == 'draw':
            # Case 2: Draw
            if session.get('player_color') == 'black':
                # Server (Black) sends draw message
                send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="NONE")
            else:
                # Client (White) sends acknowledgement
                send_message(sock, PROTOCOL_CODES["OK"])
        else:
            # Case 1: Win/Loss
            if session.get('player_color') == 'black':
                # Server (Black) sends game end message
                if data.get('winner') == 'black':
                    # Black wins
                    send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="B")
                else:
                    # White wins
                    send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="W")
            else:
                # Client (White) always sends acknowledgement
                send_message(sock, PROTOCOL_CODES["OK"])
        
        logger.info(f"Game over message sent for session: {sid}")

# 启动函数
def run_server():
    # 启动TCP消息处理线程
    threading.Thread(target=tcp_message_handler, daemon=True).start()
    
    # 启动Socket.IO服务器
    host = '0.0.0.0'
    port = int(os.environ.get('PORT', 5001))
    
    logger.info(f"Starting server at {host}:{port}")
    socketio.run(app, host=host, port=port, debug=False, use_reloader=False)

if __name__ == '__main__':
    run_server()