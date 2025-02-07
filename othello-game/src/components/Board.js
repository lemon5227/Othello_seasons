// Board.js
import React, { useState } from 'react';
import Cell from './Cell';
import '../styles/Board.css';  // Import the CSS file for Board component

const Board = () => {
  const initialBoard = Array(8).fill(Array(8).fill(null));
  const [board, setBoard] = useState(initialBoard);

  const handleCellClick = (row, col) => {
    console.log(`Clicked on cell: (${row}, ${col})`);
  };

  return (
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
            />
          ))}
        </div>
      ))}
    </div>
  );
};

export default Board;
