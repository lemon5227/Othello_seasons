// Controls.js
import React from 'react';

const Controls = ({ onStart, onReset }) => {
  return (
    <div className="controls">
      {/* Buttons to start and reset the game */}
      <button onClick={onStart}>Start Game</button>
      <button onClick={onReset}>Reset Game</button>
    </div>
  );
};

export default Controls;
    