import { FaMicrophone } from 'react-icons/fa';
import React, { useState } from 'react';
import { GameHandlers } from './gameLogic';
import { BASE_URL } from '../config';

const Controls = ({ 
  board,
  currentPlayer,
  setBoard,
  setScores,
  setCurrentPlayer,
  onReset,
  gameMode // 添加gameMode属性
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
        throw new Error(`Request failed (${response.status})`);
      }

      const data = await response.json();
      
      if (!data.valid) {
        throw new Error('Invalid move command');
      }
      
      const { row, col } = data.position;
      
      // 检查移动是否有效
      const validMoves = GameHandlers[gameMode].handleMove(board, row, col, currentPlayer);
      if (!validMoves) {
        throw new Error('Invalid move for current position');
      }
      
      // 应用移动
      const result = GameHandlers[gameMode].handleMove(board, row, col, currentPlayer);
      if (!result) return;
      
      // 设置翻转动画
      setBoard(prev => {
        const temp = prev.map(r => [...r]);
        result.flippedCells.forEach(([x, y]) => {
          temp[x][y] = 'flipping';
        });
        temp[row][col] = 'flipping';
        return temp;
      });
      
      setTimeout(() => {
        setBoard(result.newBoard);
        setScores(calculateScore(result.newBoard));
        setCurrentPlayer(result.nextPlayer);
      }, 300);
      
    } catch (err) {
      setError(err.message || 'Voice command failed');
    } finally {
      setIsListening(false);
    }
  };
  
  const calculateScore = (board) => {
    let black = 0, white = 0;
    board.forEach(row => row.forEach(cell => {
      if (cell === 'black' || cell === 'flipping-black') black++;
      if (cell === 'white' || cell === 'flipping-white') white++;
    }));
    return { black, white };
  };

  return (
    <div className="controls-container">
      <button onClick={onReset}>
        Reset Game
      </button>
      
      <button
        className={`voice-control ${isListening ? 'listening' : ''}`}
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