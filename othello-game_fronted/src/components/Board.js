// src/components/Board.js
import React, { useState, useEffect} from 'react';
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
  const [isFetching, setIsFetching] = useState(false);


  useEffect(() => {
    const moves = getValidMoves(board, currentPlayer);
    setValidMoves(moves);
  
    // 游戏结束判断逻辑
    if (moves.length === 0) {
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
  
        // send POST request to AI server
        const response = await fetch("http://localhost:5000/ai/move", {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board: aiBoard, player: -1 }),
          signal: abortController.signal // 关键：绑定中止控制器
        });
  
        // quit if the request was aborted
        if (abortController.signal.aborted) return;
  
        // handle AI response
        const { col: aiCol, row: aiRow } = await response.json();
        const latestValidMoves = getValidMoves(board, currentPlayer);
  
        // validate AI move
        if (!latestValidMoves.some(([r, c]) => r === aiRow && c === aiCol)) {
          setCurrentPlayer('black');
          return;
        }
  
        // handle AI move
        const result = GameHandlers[gameMode].handleMove(board, aiRow, aiCol, currentPlayer);
        if (!result) return;
  
        // update board with flipping animation
        setBoard(prev => {
          const temp = prev.map(r => [...r]);
          result.flippedCells.forEach(([x, y]) => temp[x][y] = 'flipping');
          temp[aiRow][aiCol] = 'flipping';
          return temp;
        });
  
        // update board after flipping animation
        setTimeout(() => {
          setBoard(result.newBoard);
          const scores = calculateScore(result.newBoard);
          setBlackScore(scores.black);
          setWhiteScore(scores.white);
          setCurrentPlayer(result.nextPlayer);
        }, 300);
  
      } catch (error) {
        if (error.name !== 'AbortError') {
          alert("AI move failed. Please try again.");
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
    )return;

    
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
      console.log('Player switched to:', result.nextPlayer);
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