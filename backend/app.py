from flask import Flask, jsonify
from flask_socketio import SocketIO
import numpy as np
import random
from threading import Lock
from IA import get_ai_move_from_json

# Initialize Flask and WebSocket
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")


### 1️⃣ Handle speech input from the frontend
@socketio.on("speech_move")
def handle_speech_move(data):
    """
    When the frontend sends a speech command:
    1. Process the received speech data
    2. Validate if the move is legal
    3. Broadcast the move to the opponent's Raspberry Pi
    """
    pass  # Call the speech recognition function (Handled by Joris)

### 2️⃣ Handle AI move request (if playing against AI)
@socketio.on("request_ai_move")
def handle_ai_move(data):
    """
    1. Compute the AI's best move
    2. Send the AI's move result back to the frontend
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
