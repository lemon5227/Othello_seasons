import React from 'react';
import Board from './components/Board';
import Score from './components/Score';
import Controls from './components/Controls';
import './App.css';  // Import global styles

function App() {
  const [blackScore, setBlackScore] = React.useState(0);
  const [whiteScore, setWhiteScore] = React.useState(0);

  const handleStart = () => {
    console.log("Game Started!");
  };

  const handleReset = () => {
    console.log("Game Reset!");
  };

  return (
    <div className="App">
      <h1>Othello Game</h1>
      <Score blackScore={blackScore} whiteScore={whiteScore} />
      <Board />
      <Controls onStart={handleStart} onReset={handleReset} />
    </div>
  );
}

export default App;
