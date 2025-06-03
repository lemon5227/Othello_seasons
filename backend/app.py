from flask import Flask, jsonify, request
from flask_socketio import SocketIO
import numpy as np
import random
import threading
from game_logic.IA import get_ai_move_from_json
from game_logic.IA_ML import get_ai_move_ML_from_json
from flask_cors import CORS
from audio_processing.voice_recognition import take_command
from communication.TCP import start_connection, build_message, receive_message, send_message
import socket
import select
import time

# Initialize Flask and WebSocket
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global variables for TCP connections and game sessions
tcp_connections = {}  # {opponent IP: socket connection}
game_sessions = {}     # {socket.id: opponent IP}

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

# === Utility functions ===
def get_local_ip():
    """Get the local IP address of the Raspberry Pi"""
    try:
        # Create a temporary socket to determine local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except:
        return "127.0.0.1"

def connect_to_opponent(role, opponent_ip):
    """Establish TCP connection to opponent Raspberry Pi"""
    print(f"Connecting to opponent: role={role}, IP={opponent_ip}")
    try:
        # Establish connection using TCP module
        conn = start_connection(get_local_ip(), opponent_ip, role)
        if conn:
            tcp_connections[opponent_ip] = conn
            print(f"Successfully connected to opponent {opponent_ip}")
            return True
        return False
    except Exception as e:
        print(f"Connection failed: {str(e)}")
        return False

# === TCP listener thread ===
def tcp_listener_thread():
    """Background thread: Listen for incoming messages from opponent Raspberry Pis"""
    while True:
        # Prepare list of sockets to monitor
        sockets = list(tcp_connections.values())
        if not sockets:
            time.sleep(0.5)
            continue
            
        # Use select to poll for readable sockets
        readable, _, _ = select.select(sockets, [], [], 0.5)
        for sock in readable:
            try:
                # Find which opponent this socket belongs to
                opponent_ip = None
                for ip, conn in tcp_connections.items():
                    if conn == sock:
                        opponent_ip = ip
                        break
                
                if not opponent_ip:
                    continue
                    
                # Receive and parse message
                move, player, code = receive_message(sock)
                print(f"Received message from {opponent_ip}: code={code}, move={move}, player={player}")
                
                # Handle different message types
                if code == 200:  # Move message
                    # Format: 200|A1|black -> move = ('A', 1)
                    row = int(move[1]) if isinstance(move, tuple) and len(move) > 1 else None
                    col = ord(move[0]) - ord('A') if isinstance(move, tuple) and len(move) > 0 else None
                    
                    # Notify all frontends of this message
                    socketio.emit('opponent_move', {
                        'opponent_ip': opponent_ip,
                        'row': row,
                        'col': col,
                        'player': player
                    })
                
                elif code == 201:  # Reset message
                    socketio.emit('opponent_reset', {'opponent_ip': opponent_ip})
                    
            except Exception as e:
                print(f"Error processing TCP message: {str(e)}")
                # Connection might be broken, remove it
                if opponent_ip in tcp_connections:
                    tcp_connections.pop(opponent_ip)
                    print(f"Disconnected: {opponent_ip}")
        
        time.sleep(0.1)

# Start TCP listener thread
threading.Thread(target=tcp_listener_thread, daemon=True).start()

# === 3️⃣ Board synchronization between Raspberry Pi devices ===
@socketio.on("sync_board")
def handle_sync_board(data):
    """
    Handle board synchronization requests from frontend
    """
    print("Received sync_board request")
    opponent_ip = data.get("opponent_ip")
    board_state = data.get("board")
    current_player = data.get("current_player")
    
    if not opponent_ip or opponent_ip not in tcp_connections:
        print(f"Error: Opponent not set or not connected: {opponent_ip}")
        socketio.emit('connection_error', {
            'message': f"Cannot sync board: Not connected to opponent {opponent_ip}"
        })
        return
    
    try:
        # Build board state message (code 100 = board state)
        # Simplified: Send only the current player instead of entire board
        send_message(tcp_connections[opponent_ip], 100, move=None, player=current_player)
        print(f"Sent board state to {opponent_ip}, current player: {current_player}")
        
    except Exception as e:
        print(f"Failed to send board state: {str(e)}")
        socketio.emit('connection_error', {
            'message': f"Failed to send board state to {opponent_ip}: {str(e)}"
        })
        # Remove disconnected connection
        tcp_connections.pop(opponent_ip, None)

# === SocketIO event handlers ===
@socketio.on('connect')
def handle_connect():
    """Handle new client connection"""
    print(f"Client connected: {request.sid}")
    socketio.emit('local_ip', {'ip': get_local_ip()}, room=request.sid)

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    sid = request.sid
    print(f"Client disconnected: {sid}")
    
    # Clean up related connections
    if sid in game_sessions:
        opponent_ip = game_sessions[sid]
        if opponent_ip in tcp_connections:
            tcp_connections[opponent_ip].close()
            tcp_connections.pop(opponent_ip)
        game_sessions.pop(sid)

@socketio.on('set_game_session')
def handle_set_game_session(data):
    """Set game session (role and opponent)"""
    sid = request.sid
    role = data.get('role')
    opponent_ip = data.get('opponent_ip')
    
    print(f"Setting game session: sid={sid}, role={role}, opponent={opponent_ip}")
    
    if not role or not opponent_ip:
        print("Error: Missing role or opponent IP")
        return
    
    # Store game session
    game_sessions[sid] = opponent_ip
    
    # Establish connection to opponent
    if connect_to_opponent(role, opponent_ip):
        socketio.emit('connection_established', {'opponent_ip': opponent_ip}, room=sid)
    else:
        socketio.emit('connection_failed', {
            'message': f"Failed to connect to opponent {opponent_ip}, please verify IP address"
        }, room=sid)

@socketio.on('send_move')
def handle_send_move(data):
    """Handle move sent from frontend"""
    sid = request.sid
    if sid not in game_sessions:
        print(f"Error: No game session set for sid: {sid}")
        return
    
    opponent_ip = game_sessions[sid]
    row = data.get('row')
    col = data.get('col')
    player = data.get('player')
    
    if opponent_ip not in tcp_connections:
        print(f"Error: Not connected to opponent {opponent_ip}")
        socketio.emit('connection_error', {
            'message': f"Not connected to opponent {opponent_ip}"
        }, room=sid)
        return
    
    try:
        # Build move message (code 200 = move)
        # Move format: ('A', 1)
        col_char = chr(col + ord('A'))
        send_message(tcp_connections[opponent_ip], 200, move=(col_char, row + 1), player=player)
        print(f"Sent move to {opponent_ip}: {col_char}{row + 1} ({player})")
    
    except Exception as e:
        print(f"Failed to send move: {str(e)}")
        socketio.emit('connection_error', {
            'message': f"Failed to send move to opponent {opponent_ip}: {str(e)}"
        }, room=sid)
        # Remove disconnected connection
        tcp_connections.pop(opponent_ip, None)

@socketio.on('send_reset')
def handle_send_reset(data):
    """Handle reset request from frontend"""
    sid = request.sid
    if sid not in game_sessions:
        return
    
    opponent_ip = game_sessions[sid]
    if opponent_ip not in tcp_connections:
        return
    
    try:
        # Send reset message (code 201 = reset)
        send_message(tcp_connections[opponent_ip], 201)
        print(f"Sent reset request to {opponent_ip}")
    
    except Exception as e:
        print(f"Failed to send reset: {str(e)}")
        tcp_connections.pop(opponent_ip, None)

# === 4️⃣ Start the Flask WebSocket server ===
if __name__ == "__main__":
    print(f"Server started, local IP: {get_local_ip()}")
    socketio.run(app, host="0.0.0.0", port=5001, debug=True)