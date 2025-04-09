import React, { useState, useEffect } from "react";
import Board from "./components/Board";
import Controls from "./components/Controls";
import GameMode from "./components/GameMode";
import { initializeBoard } from "./components/gameLogic";
import "./App.css";

function App() {
  const [gameMode, setGameMode] = useState(null);
  const [board, setBoard] = useState(initializeBoard());
  const [currentPlayer, setCurrentPlayer] = useState('black');
  const [scores, setScores] = useState({ black: 2, white: 2 });

  // 模式选择后自动初始化
  useEffect(() => {
    if (gameMode) {
      const newBoard = initializeBoard();
      setBoard(newBoard);
      setCurrentPlayer('black');
      setScores({ black: 2, white: 2 });
    }
  }, [gameMode]);

  // 重置功能
  const resetGame = () => {
    const newBoard = initializeBoard();
    setBoard(newBoard);
    setCurrentPlayer('black');
    setScores({ black: 2, white: 2 });
  };

  return (
    <div className="App">
      <h1>Othello Game</h1>

      {!gameMode ? (
        <GameMode onSelectMode={setGameMode} />
      ) : (
        <>
          <button className="back-button" onClick={() => setGameMode(null)}>
            ⬅ Back to Mode Selection
          </button>
          
          <Board
            gameMode={gameMode}
            board={board}
            setBoard={setBoard}
            currentPlayer={currentPlayer}
            setCurrentPlayer={setCurrentPlayer}
            scores={scores}
            setScores={setScores}
          />
          
          <Controls
            board={board}
            currentPlayer={currentPlayer}
            setBoard={setBoard}
            setScores={setScores}
            setCurrentPlayer={setCurrentPlayer} 
            onReset={resetGame}
          />
        </>
      )}
    </div>
  );
}

export default App;