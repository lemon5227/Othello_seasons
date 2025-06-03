// src/components/Controls.js
import { FaMicrophone } from 'react-icons/fa';
import React, { useState } from 'react';
import { 
  getValidMoves,
  makeMove,
  calculateScore 
} from './gameLogic';
import { BASE_URL } from '../config';

const Controls = ({ 
  board,
  currentPlayer,
  setBoard,
  setScores,
  setCurrentPlayer, 
  onReset 
}) => {
  const [isListening, setIsListening] = useState(false);
  const [error, setError] = useState(null);  

  const handleVoiceCommand = async () => {  
    setIsListening(true);
    setError(null);
    
    try {
      const response = await fetch(`${BASE_URL}/speech/move`, {
        method: 'POST'
      });
      if (!response.ok) {
        throw new Error('Request failed(${response.status})');
      }

      const data = await response.json();
      
      // parse the command
      //  return jsonify({
      //          "valid": True,
      //          "position": {"row": row, "col": col},
      //          "raw": result["command"]
      //      })

      const { valid, position } = data;
      if (!valid) {
        throw new Error('Invalid move');
      }
      const { row, col } = position;
      
      if (isValidMove(row, col)) {
        applyMove(row, col);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setIsListening(false);
    }
  };

  const isValidMove = (row, col) => {
    const validMoves = getValidMoves(board, currentPlayer);
    return validMoves.some(([r, c]) => r === row && c === col);
  };

  const applyMove = (row, col) => {
    const result = makeMove(board, row, col, currentPlayer);
    if (result) {
      setBoard(result.newBoard);
      setScores(calculateScore(result.newBoard));
      setCurrentPlayer(currentPlayer === 'black' ? 'white' : 'black');
    }
  };

  return (
    <div className="controls-container">
      <button onClick={onReset}>
        Reset Game
      </button>
      
      <button
        className={` ${isListening ? 'listening' : ''}`}
        onClick={handleVoiceCommand}  
        disabled={isListening}
        
      >
          <FaMicrophone style={{ 
            width: 20, 
            height: 20, 
            marginRight: 8,
            color: isListening ? '#ff0000' : '#fff' 
          }}/>
        {isListening ? 'Listening...' : 'Voice Move'}
      </button>
      
      {error && <div className="error-message">{error}</div>}
    </div>
  );
};

export default Controls;