from flask import Flask, jsonify, request
from flask_socketio import SocketIO
import numpy as np
import random
import threading
from game_logic.IA import get_ai_move_from_json
from flask_cors import CORS
from audio_processing.voice_recognition import take_command

# Initialize Flask and WebSocket
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")


### 1️⃣ Handle speech input from the frontend
@app.route('/speech/move', methods=['GET'])
def handle_speech_move(data):
    """
    When the frontend sends a speech command:
    1. Process the received speech data
    2. Validate if the move is legal
    3. Broadcast the move to the opponent's Raspberry Pi
    """
    try:
        
        # Start recognition in a separate thread to avoid blocking
        def speech_thread():
            command = take_command()
            if command:
                # Convert "A1" to {row: 0, col: 0} format
                col = ord(command[0].upper()) - ord('A')
                row = int(command[1]) - 1
                socketio.emit("speech_response", {
                    "success": True,
                    "move": {"row": row, "col": col},
                    "raw_text": command
                })
            else:
                socketio.emit("speech_response", {
                    "success": False,
                    "message": "No valid command detected"
                })
        
        threading.Thread(target=speech_thread, daemon=True).start()
        
    except Exception as e:
        print(f"Error in handle_speech_move: {str(e)}")
        socketio.emit("speech_response", {
            "success": False,
            "message": f"Error: {str(e)}"
        })

### 2️⃣ Handle AI move request (if playing against AI)
### HTTP Route for AI Move ###
@app.route('/ai/move', methods=['POST','OPTIONS'])
def handle_ai_move_http():
    """
    Handle HTTP request for AI move
    """
    if request.method == 'OPTIONS':
        return jsonify({"message": "CORS preflight passed"}), 200
    data = request.json  # Get JSON data from POST request
    #print(data)    
    move = get_ai_move_from_json(data)
    if move:
        row, col = move
        #print(f"AI plays {chr(col + ord('A'))}{row + 1}")
        return jsonify({"row": row, "col": col})
    else:
        return jsonify({"row": None, "col": None}), 400  # Bad Request if no move

### WebSocket Route for AI Move ###
@socketio.on("request_ai_move")
def handle_ai_move_ws(data):
    """
    Handle WebSocket event for AI move
    """
    move = get_ai_move_from_json(data)
    if move:
        row, col = move
        emit("ai_move_response", {"row": row, "col": col})
    else:
        emit("ai_move_response", {"row": None, "col": None})
    

### 3️⃣ Synchronize board state between two Raspberry Pi devices
@socketio.on("sync_board")
def handle_sync_board(data):
    """
    1. Receive board updates from one client
    2. Broadcast the updated board state to the opponent
    """
    pass  # Ensure board synchronization between the two Raspberry Pi devices

### 4️⃣ Start the Flask WebSocket server
if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
