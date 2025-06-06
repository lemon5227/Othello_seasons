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
game_sessions = {}    
tcp_connections = {}  
active_connections = {} 
connection_lock = threading.Lock()

#create Flask app
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

#HTTP Route Section

@app.route('/speech/move', methods=['POST'])
def handle_speech_request():
    """Handle speech movement recognition request"""
    logger.info("Handling speech request")
    try:
        #call the voice recognition module
        result = take_command()
        
        if result["success"]:
            try:
                #convert a command string to tuple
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
        #call the AI fonction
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

#online part Socket.IO Events
def build_message(code, move_str=None, player_char=None):
    """
    Build protocol commun message format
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
                #create server socket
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
                            #save connection
                            with connection_lock:
                                tcp_connections[sid] = client_sock
                                active_connections[sid] = datetime.now()
                                game_sessions[sid]['opponent_ip'] = client_ip
                            #notify frontend
                            socketio.emit('client_connected', {
                                'client_ip': client_ip
                            }, room=sid)
                            #send initialization  game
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
    threading.Thread(target=server_listener, daemon=True).start()

def tcp_message_handler():
    """Handle all incoming TCP messages"""
    logger.info("TCP message handler started")
    while True:
        try:
            # Check all actives connection
            with connection_lock:
                sockets_to_check = list(tcp_connections.values())
            if not sockets_to_check:
                time.sleep(0.1)
                continue
              # Check which socket have data to read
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
                    #handle MOVE messagde
                    elif code == PROTOCOL_CODES["MOVE"]:
                        if len(parts) >= 3:
                            position = parts[1]
                            player_char = parts[2]
                              #convert to row-column coordinates (string to tuple)
                            col_char = position[0].upper()
                            row_num = int(position[1])
                            col = ord(col_char) - 65
                            row = row_num - 1
                            # Forward to frontend
                            socketio.emit('opponent_move', {
                                'row': row,
                                'col': col,
                                'player': 'black' if player_char == 'B' else 'white'
                            }, room=session_id)
                            logger.info(f"Forwarded move to frontend: row={row}, col={col}")

                    #handle game end
                    elif code == PROTOCOL_CODES["END_GAME"]:
                        socketio.emit('game_ended', {
                            'message': "Game ended by opponent"
                        }, room=session_id)
                        logger.info(f"Game ended by opponent: {session_id}")
                    
                    #handle resignation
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
        #clean connections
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
    
    #start TCP server listener
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_sock.bind(('0.0.0.0', PORT))
        server_sock.listen(1)
        logger.info(f"[TCP SERVER] Server listening on port {PORT}")
        
        #get local IP and send it to frontend
        local_ip = get_local_ip().json['ip']
        socketio.emit('local_ip', {'ip': local_ip}, room=sid)
        socketio.emit('server_started', {'ip': local_ip}, room=sid)
        
        #wait for client connection
        client_sock, addr = server_sock.accept()
        client_ip = addr[0]
        logger.info(f"[TCP SERVER] Client connected: {client_ip}")
        
        #notify frontend
        with connection_lock:
            tcp_connections[sid] = client_sock
            game_sessions[sid] = {
                'role': 'server',
                'opponent_ip': client_ip,
                'player_color': 'black'
            }
        
        socketio.emit('set_player_color', {'color': 'black'}, room=sid)
        socketio.emit('client_connected', {'client_ip': client_ip}, room=sid)
    except Exception as e:
        logger.error(f"Error starting server: {str(e)}")
        socketio.emit('server_error', {'message': str(e)}, room=sid)
    finally:
        server_sock.close()

@socketio.on('connect_to_server')
def handle_connect_to_server(data):
    """connect to specified server"""
    sid = request.sid
    server_ip = data.get('ip')
    
    if not server_ip:
        socketio.emit('connection_failed', {'message': "Missing server IP"}, room=sid)
        return
    try:
        logger.info(f"[CLIENT] Connecting to server at {server_ip}:{PORT}")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((server_ip, PORT))
        with connection_lock:
            tcp_connections[sid] = sock
            game_sessions[sid] = {
                'role': 'client',
                'opponent_ip': server_ip,
                'player_color': 'white'
            }
        
        socketio.emit('set_player_color', {'color': 'white'}, room=sid)
        socketio.emit('connection_established', {'server_ip': server_ip}, room=sid)
        
        #send init message
        send_message(sock, PROTOCOL_CODES["INIT"])
        
    except Exception as e:
        logger.error(f"Error connecting to server: {str(e)}")
        socketio.emit('connection_failed', {'message': str(e)}, room=sid)

@socketio.on('send_move')
def handle_send_move(data):
    """处理从前端发起的移动请求"""
    sid = request.sid
    logger.info(f"Received move from frontend: sid={sid}, data={data}")
    
    #retrieve session
    if sid not in game_sessions:
        logger.error(f"Error: No game session for sid={sid}")
        return
        
    session = game_sessions[sid]
    
    #retrieve TCP connection
    if sid not in tcp_connections:
        logger.error(f"Error: No TCP connection for sid={sid}")
        return
        
    sock = tcp_connections[sid]
    
    row = data['row']
    col = data['col']
    player_color = session['player_color']
    #convert tuple to string
    col_char = chr(65 + col)
    move_str = f"{col_char}{row + 1}"
    player_char = 'B' if player_color == 'black' else 'W'
    #send move message
    if send_message(sock, PROTOCOL_CODES["MOVE"], move_str, player_char):
        logger.info(f"Sent MOVE to opponent: {move_str} ({player_char})")
    else:
        logger.error(f"Failed to send move")

@socketio.on('end_game')
def handle_end_game():
    """handle end game"""
    sid = request.sid
    logger.info(f"Ending game for session: {sid}")
    
    if sid in tcp_connections:
        sock = tcp_connections[sid]
        session = game_sessions.get(sid, {})
        player_char = 'B' if session.get('player_color') == 'black' else 'W'
        send_message(sock, PROTOCOL_CODES["END_GAME"], player_char=player_char)
        
    #clean connection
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
          #handle different winning scenarios
        if data.get('winner') == 'draw':
            #Draw
            if session.get('player_color') == 'black':
                # Server sends draw message
                send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="NONE")
            else:
                # Client sends OK message
                send_message(sock, PROTOCOL_CODES["OK"])
        else:
            #Win/Loss
            if session.get('player_color') == 'black':
                # Server sends game end message
                if data.get('winner') == 'black':
                    # Black wins
                    send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="B")
                else:
                    # White wins
                    send_message(sock, PROTOCOL_CODES["END_GAME"], player_char="W")
            else:
                # Client sends OK message
                send_message(sock, PROTOCOL_CODES["OK"])
        
        logger.info(f"Game over message sent for session: {sid}")


def run_server():
    #start TCP message handling thread
    threading.Thread(target=tcp_message_handler, daemon=True).start()
    
    #start Socket.IO server
    host = '0.0.0.0'
    port = int(os.environ.get('PORT', 5001))
    
    logger.info(f"Starting server at {host}:{port}")
    socketio.run(app, host=host, port=port, debug=False, use_reloader=False)

if __name__ == '__main__':
    run_server()