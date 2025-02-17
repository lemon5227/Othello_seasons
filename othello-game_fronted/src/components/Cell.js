// Cell.js
import React from 'react';

const Cell = ({ row, col, value, onClick }) => {
  return (
    <div
      className={`cell ${value}`}
      onClick={onClick}
      style={{
        width: '50px',
        height: '50px',
        border: '1px solid #000',
        display: 'inline-block',
        textAlign: 'center',
        lineHeight: '50px',
        backgroundColor: '#f0f0f0', // Background color of the cell
        cursor: 'pointer', // Adding pointer cursor to indicate clickability
      }}
    >
      {/* Display the piece (black or white) */}
      {value && <div className={`piece ${value}`}>{value === 'black' ? '●' : '○'}</div>}
    </div>
  );
};

export default Cell;
