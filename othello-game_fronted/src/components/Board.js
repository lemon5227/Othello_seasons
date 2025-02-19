import React, { useState, useEffect, useCallback, useMemo } from 'react';
import Cell from './Cell';
import '../styles/Board.css';

const Board = () => {
  const initialBoard = Array(8).fill(null).map(() => Array(8).fill(null));
  initialBoard[3][3] = 'white';
  initialBoard[3][4] = 'black';
  initialBoard[4][3] = 'black';
  initialBoard[4][4] = 'white';

  const [board, setBoard] = useState(initialBoard);
  const [currentPlayer, setCurrentPlayer] = useState('black');
  const [blackScore, setBlackScore] = useState(2);
  const [whiteScore, setWhiteScore] = useState(2);
  const [validMoves, setValidMoves] = useState([]);

  // 使用 useMemo 缓存 directions 数组
  const directions = useMemo(() => [
    [-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [-1, 1], [1, -1], [1, 1]
  ], []);

  // 使用 useCallback 来缓存 getValidMoves，只有在 board 或 currentPlayer 变化时才会重新创建
  const getValidMoves = useCallback((player, boardState) => {
    let moves = [];

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        if (boardState[row][col] !== null) continue;

        for (let [dx, dy] of directions) {
          let x = row + dx;
          let y = col + dy;
          let foundOpponent = false;

          while (x >= 0 && x < 8 && y >= 0 && y < 8 && boardState[x][y] !== null && boardState[x][y] !== player) {
            foundOpponent = true;
            x += dx;
            y += dy;
          }

          if (foundOpponent && x >= 0 && x < 8 && y >= 0 && y < 8 && boardState[x][y] === player) {
            moves.push([row, col]);
            break;
          }
        }
      }
    }

    return moves;
  }, [directions]);  // directions 不变，其他依赖项是 board 和 currentPlayer

  useEffect(() => {
    setValidMoves(getValidMoves(currentPlayer, board));
  }, [board, currentPlayer, getValidMoves]);  // 依赖 getValidMoves，这样它会在 getValidMoves 更新时重新运行

  const handleCellClick = (row, col) => {
    if (board[row][col] !== null) return;

    let newBoard = board.map(row => [...row]);
    let validMove = false;

    directions.forEach(([dx, dy]) => {
      let flipped = [];
      let x = row + dx;
      let y = col + dy;

      while (x >= 0 && x < 8 && y >= 0 && y < 8 && newBoard[x][y] !== null && newBoard[x][y] !== currentPlayer) {
        flipped.push([x, y]);
        x += dx;
        y += dy;
      }

      if (flipped.length > 0 && x >= 0 && x < 8 && y >= 0 && y < 8 && newBoard[x][y] === currentPlayer) {
        validMove = true;
        flipped.forEach(([fx, fy]) => {
          newBoard[fx][fy] = currentPlayer;
        });
      }
    });

    if (!validMove) return;

    newBoard[row][col] = currentPlayer;
    setBoard(newBoard);
    setCurrentPlayer(currentPlayer === 'black' ? 'white' : 'black');
    calculateScore(newBoard);
  };

  const calculateScore = (newBoard) => {
    let black = 0;
    let white = 0;

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        if (newBoard[row][col] === 'black') black++;
        if (newBoard[row][col] === 'white') white++;
      }
    }

    setBlackScore(black);
    setWhiteScore(white);
  };

  return (
    <div className="board-container">
      <h2>Current Player: {currentPlayer}</h2>
      <h3>Black: {blackScore} - White: {whiteScore}</h3>

      <div className="column-labels">
        <div className="corner-space"></div>
        {["A", "B", "C", "D", "E", "F", "G", "H"].map((label, index) => (
          <div key={index} className="column-label">{label}</div>
        ))}
      </div>

      <div className="board-wrapper">
        <div className="row-labels">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((label, index) => (
            <div key={index} className="row-label">{label}</div>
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
    </div>
  );
};

export default Board;
