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
  setScores,
  socket,
  peerIP,
  role
}) => {
  const [validMoves, setValidMoves] = useState([]);
  const [winner, setWinner] = useState(null);
  const [isFlipping, setIsFlipping] = useState(false);
  const [isMyTurn, setIsMyTurn] = useState(true); // Track if it's player's turn (online mode)

  // Effect to update valid moves and check game status
  useEffect(() => {
    const moves = getValidMoves(board, currentPlayer);
    setValidMoves(moves);
  
    // Check if the game has ended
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

  // Effect to handle opponent moves in online mode
  useEffect(() => {
    if (gameMode !== 'online' || !socket) return;
    
    const handleOpponentMove = (data) => {
      const { row, col, player } = data;
      
      // Apply opponent's move to the board
      const result = GameHandlers[gameMode].handleMove(board, row, col, player);
      if (!result) return;
      
      // Flip animation for opponent's move
      setBoard(prev => {
        const temp = prev.map(r => [...r]);
        result.flippedCells.forEach(([x, y]) => temp[x][y] = 'flipping');
        temp[row][col] = 'flipping';
        return temp;
      });
      
      setTimeout(() => {
        setBoard(result.newBoard);
        const newScores = calculateScore(result.newBoard);
        setScores(newScores);
        
        // Set to local player's turn
        setCurrentPlayer(player === 'black' ? 'white' : 'black');
        setIsMyTurn(true);
      }, 300);
    };
    
    socket.on('opponent_move', handleOpponentMove);
    
    // Clean up event listener
    return () => {
      socket.off('opponent_move', handleOpponentMove);
    };
  }, [board, gameMode, socket, setBoard, setScores, setCurrentPlayer]);

  // Effect to determine turn in online mode
  useEffect(() => {
    if (gameMode === 'online') {
      const isServer = role === 'server';
      const isBlackAndServer = (currentPlayer === 'black' && isServer);
      const isWhiteAndClient = (currentPlayer === 'white' && !isServer);
      setIsMyTurn(isBlackAndServer || isWhiteAndClient);
    }
  }, [gameMode, role, currentPlayer]);

  // Effect for AI moves (non-online mode)
  useEffect(() => {
    if (gameMode === 'online') return;
    
    const abortController = new AbortController();
  
    const fetchAIMove = async () => {
      if (gameMode !== 'ai' || currentPlayer !== 'white' || winner) return;
  
      try {
        // Convert board to numeric format for AI
        const aiBoard = board.map(row => 
          row.map(cell => cell === 'black' ? 1 : cell === 'white' ? -1 : 0)
        );
  
        // Request AI move from backend
        const response = await fetch("http://localhost:5000/ai/move", {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board: aiBoard, player: -1 }),
          signal: abortController.signal                                                                                  
        });
  
        if (abortController.signal.aborted) return;
  
        // Process AI response
        const { col: aiCol, row: aiRow } = await response.json();
        const latestValidMoves = getValidMoves(board, currentPlayer);
  
        // Validate AI move
        if (!latestValidMoves.some(([r, c]) => r === aiRow && c === aiCol)) {
          setCurrentPlayer('black');
          return;
        }
  
        // Apply AI move
        const result = GameHandlers[gameMode].handleMove(board, aiRow, aiCol, currentPlayer);
        if (!result) return;
  
        // Flip animation for AI move
        setBoard(prev => {
          const temp = prev.map(r => [...r]);
          result.flippedCells.forEach(([x, y]) => temp[x][y] = 'flipping');
          temp[aiRow][aiCol] = 'flipping';
          return temp;
        });
  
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
  }, [gameMode, currentPlayer, winner, board, setBoard, setScores, setCurrentPlayer]); 

  // Handle player cell click
  const handleCellClick = (row, col) => {
    if (
      board[row][col] !== null || 
      winner || 
      !validMoves.some(([r, c]) => r === row && c === col) ||
      (gameMode === 'online' && !isMyTurn) // Prevent moves when not player's turn
    ) return;
    
    const handler = GameHandlers[gameMode];
    const result = handler.handleMove(board, row, col, currentPlayer);
    
    if (!result) return;

    // For online mode: notify opponent of the move
    if (gameMode === 'online' && socket && peerIP) {
      socket.emit('send_move', {
        row: row,
        col: col,
        player: currentPlayer
      });
      setIsMyTurn(false); // Switch to opponent's turn
    }

    // Flip animation for player move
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
      <h2>Current Player: {currentPlayer}</h2>
      
      {/* Show turn status in online mode */}
      {gameMode === 'online' && (
        <h3>Status: {isMyTurn ? 'Your turn' : 'Opponent\'s turn'}</h3>
      )}
      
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
                  disabled={gameMode === 'online' && !isMyTurn} // Disable when not player's turn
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
            <button onClick={() => window.location.reload()}>Play Again</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Board;