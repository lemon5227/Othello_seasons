import React from 'react';
import '../styles/Cell.css';

const Cell = ({ row, col, value, onClick, isHint, hintColor }) => {
  return (
    <div className="cell" onClick={onClick}>
      {value && <div className={`piece ${value}`}></div>}
      {isHint && !value && <div className={`piece hint ${hintColor}`}></div>}
    </div>
  );
};

export default Cell;
