import React, { useState } from "react";
import Board from "./components/Board";
import Controls from "./components/Controls";
import GameMode from "./components/GameMode";
import "./App.css";

function App() {
  const [gameMode, setGameMode] = useState(null);

  const handleSelectMode = (mode) => {
    setGameMode(mode);
    console.log(`Selected Mode: ${mode}`);
  };

  const handleBackToModeSelection = () => {
    setGameMode(null);
  };

  const handleStart = () => {
    console.log("Game Started!");
  };

  const handleReset = () => {
    console.log("Game Reset!");
  };

  return (
    <div className="App">
      <h1>Othello Game</h1>

      {!gameMode ? (
        <GameMode onSelectMode={handleSelectMode} />
      ) : (
        <>
          <button className="back-button" onClick={handleBackToModeSelection}>
            ⬅ Back to Mode Selection
          </button>
          <Board gameMode={gameMode} />
          <Controls onStart={handleStart} onReset={handleReset} />
        </>
      )}
    </div>
  );
}

export default App;
