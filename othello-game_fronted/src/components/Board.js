import React, { useEffect, useState } from 'react';
import { 
  getValidMoves,
  calculateScore,
  GameHandlers
} from './gameLogic';
import Cell from './Cell';
import '../styles/Board.css';

const Board = ({ 
  gameMode,
  board,
  setBoard,
  currentPlayer,
  setCurrentPlayer,
  scores,
  setScores
}) => {
  const [validMoves, setValidMoves] = useState([]);
  const [winner, setWinner] = useState(null);
  const [isFlipping, setIsFlipping] = useState(false);

  useEffect(() => {
    const moves = getValidMoves(board, currentPlayer);
    setValidMoves(moves);
  
    // judge if the game is over
    if (moves.length === 0) {
      const opponent = currentPlayer === 'black' ? 'white' : 'black';
      const opponentMoves = getValidMoves(board, opponent);
      
      if (opponentMoves.length === 0) {
        const newScores = calculateScore(board);
        setWinner(newScores.black > newScores.white ? 'Black Wins!' : 
                 newScores.white > newScores.black ? 'White Wins!' : 'It\'s a Tie!');
      } else {
        setCurrentPlayer(opponent);
      }
    }
  }, [board, currentPlayer]); 

  useEffect(() => {
    const abortController = new AbortController();
  
    const fetchAIMove = async () => {
      if (gameMode !== 'ai' || currentPlayer !== 'white' || winner) return;
  
      try {
        // black: 1, white: -1, empty: 0
        const aiBoard = board.map(row => 
          row.map(cell => cell === 'black' ? 1 : cell === 'white' ? -1 : 0)
        );
  
        // send the board to the AI server
        const response = await fetch("http://localhost:5000/ai/move", {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board: aiBoard, player: -1 }),
          signal: abortController.signal                                                                                  
        });
  
        if (abortController.signal.aborted) return;
  
        // handle the AI response
        const { col: aiCol, row: aiRow } = await response.json();
        const latestValidMoves = getValidMoves(board, currentPlayer);
  
        // check if the AI move is valid
        if (!latestValidMoves.some(([r, c]) => r === aiRow && c === aiCol)) {
          setCurrentPlayer('black');
          return;
        }
  
        // handle the AI move
        const result = GameHandlers[gameMode].handleMove(board, aiRow, aiCol, currentPlayer);
        if (!result) return;
  
        // update the board with flipping animation
        setBoard(prev => {
          const temp = prev.map(r => [...r]);
          result.flippedCells.forEach(([x, y]) => temp[x][y] = 'flipping');
          temp[aiRow][aiCol] = 'flipping';
          return temp;
        });
  
        // wait for the flipping animation to finish
        setTimeout(() => {
          setBoard(result.newBoard);
          const newScores = calculateScore(result.newBoard);
          setScores(newScores);
          setCurrentPlayer(result.nextPlayer);
        }, 300);
  
      } catch (error) {
        if (error.name !== 'AbortError') {
          alert("AI server is not responding. Please try again later.");
        }
      }
    };
  
    fetchAIMove();
    return () => abortController.abort();
  }, [gameMode, currentPlayer, winner]); 

  const handleCellClick = (row, col) => {
    if (board[row][col] !== null || winner) return;
    if(
      board[row][col] !== null ||
      winner ||
      !validMoves.some(([r,c]) => r === row && c === col)
    ) return;
    
    const handler = GameHandlers[gameMode];
    const result = handler.handleMove(board, row, col, currentPlayer);
    
    if (!result) return;

    // flipping animation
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
      const newScores = calculateScore(result.newBoard);
      setScores(newScores);
      setCurrentPlayer(result.nextPlayer);
    }, 300);
  };

  return (
    <div className="board-container">
      <h2>currentPlayer: {currentPlayer}</h2>
      <h3>Black: {scores.black} - White: {scores.white}</h3>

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
            <button onClick={() => window.location.reload()}>重新开始</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Board;