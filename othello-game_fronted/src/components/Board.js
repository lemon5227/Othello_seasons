// src/components/Board.js
import React, { useState, useEffect, useCallback } from 'react';
import { 
  initializeBoard,
  getValidMoves,
  calculateScore,
  GameHandlers
} from './gameLogic';
import Cell from './Cell';
import '../styles/Board.css';

const Board = ({ gameMode = 'local' }) => {
  const [board, setBoard] = useState(initializeBoard());
  const [currentPlayer, setCurrentPlayer] = useState('black');
  const [blackScore, setBlackScore] = useState(2);
  const [whiteScore, setWhiteScore] = useState(2);
  const [validMoves, setValidMoves] = useState([]);
  const [winner, setWinner] = useState(null);

  const updateValidMoves = useCallback(() => {
    const moves = getValidMoves(board, currentPlayer);
    setValidMoves(moves);
  }, [board, currentPlayer]);

  useEffect(() => {
    updateValidMoves();
  
    // 游戏结束判断逻辑
    if (validMoves.length === 0) {
      const opponent = currentPlayer === 'black' ? 'white' : 'black';
      const opponentMoves = getValidMoves(board, opponent);
      
      if (opponentMoves.length === 0) {
        const { black, white } = calculateScore(board);
        setWinner(black > white ? 'Black Wins!' : 
                 white > black ? 'White Wins!' : 'It\'s a Tie!');
      } else {
        setCurrentPlayer(opponent);
      }
    }
  }, [board, currentPlayer, updateValidMoves, validMoves]); // 添加validMoves到依赖项

  const handleCellClick = (row, col) => {
    if (board[row][col] !== null || winner) return;

    const handler = GameHandlers[gameMode];
    const result = handler.handleMove(board, row, col, currentPlayer);
    
    if (!result) return;

    // 翻转动画处理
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
      const scores = calculateScore(result.newBoard);
      setBlackScore(scores.black);
      setWhiteScore(scores.white);
      setCurrentPlayer(result.nextPlayer);
    }, 300);
  };



  return (
    <div className="board-container">
      <h2>Current Player: {currentPlayer}</h2>
      <h3>Black: {blackScore} - White: {whiteScore}</h3>

      <div className="column-labels">
        <div className="corner-space"></div>
        {["A", "B", "C", "D", "E", "F", "G", "H"].map((label, i) => (
          <div key={i} className="column-label">{label}</div>
        ))}
      </div>

      <div className="board-wrapper">
        <div className="row-labels">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((label, i) => (
            <div key={i} className="row-label">{label}</div>
          ))}
        </div>

        <div className="board">
          {board.map((row, rowIndex) => (
            <div className="row" key={rowIndex}>
              {row.map((cell, colIndex) => (
                <Cell
                  key={`${rowIndex}-${colIndex}`}
                  row={rowIndex}
                  col={colIndex}
                  value={cell}
                  onClick={() => handleCellClick(rowIndex, colIndex)}
                  isHint={validMoves.some(([r, c]) => r === rowIndex && c === colIndex)}
                  hintColor={currentPlayer}
                />
              ))}
            </div>
          ))}
        </div>
      </div>

      {winner && (
        <div className='winner-popup'>
          <canvas id='fireworks'></canvas>
          <div className='winner-box'>
            <h2>{winner}</h2>
            <button onClick={() => window.location.reload()}>Restart</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Board;