import React, { useEffect, useState, useRef } from 'react';
import { 
  getValidMoves,
  calculateScore,
  GameHandlers
} from './gameLogic';
import Cell from './Cell';
import '../styles/Board.css';
import { BASE_URL } from '../config';

const debug = true; // 调试模式开关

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
  role,  // 接收角色属性
  playerColor // 接收玩家颜色
}) => {
  const [validMoves, setValidMoves] = useState([]);
  const [winner, setWinner] = useState(null);
  const [isMyTurn, setIsMyTurn] = useState(true);
  const [aiMoveRequested, setAiMoveRequested] = useState(false);
  const aiProcessing = useRef(false);

  // 更新有效移动和检查游戏状态
  useEffect(() => {
    const moves = getValidMoves(board, currentPlayer);
    setValidMoves(moves);
  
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

  // 处理对手移动
  useEffect(() => {
    if (gameMode !== 'online' || !socket) return;
    
    const handleOpponentMove = (data) => {
      console.log('[FRONTEND] Received opponent move:', data);
      const { row, col, player } = data;
      
      const result = GameHandlers[gameMode].handleMove(board, row, col, player);
      if (!result) {
        console.error('Invalid opponent move received');
        return;
      }
      
      // 设置翻转动画
      setBoard(prev => {
        const temp = prev.map(r => [...r]);
        result.flippedCells.forEach(([x, y]) => temp[x][y] = 'flipping');
        temp[row][col] = 'flipping';
        return temp;
      });
      
      // 应用移动结果
      setTimeout(() => {
        setBoard(result.newBoard);
        const newScores = calculateScore(result.newBoard);
        setScores(newScores);
        setCurrentPlayer(result.nextPlayer);
      }, 300);
    };
    
    socket.on('opponent_move', handleOpponentMove);
    
    // Clean up event listener
    return () => {
      socket.off('opponent_move', handleOpponentMove);
    };
  }, [board, gameMode, socket, setBoard, setScores, setCurrentPlayer]);

  // 确定回合 - 修复后的逻辑
  useEffect(() => {
    if (gameMode === 'online' && playerColor) {
      // 在线模式：只有当前玩家颜色和当前回合颜色匹配时才是我的回合
      const myTurn = currentPlayer === playerColor;
      setIsMyTurn(myTurn);
      
      if (debug) {
        console.log('Turn state updated:');
        console.log(`Player Color: ${playerColor}`);
        console.log(`Current Player: ${currentPlayer}`);
        console.log(`Is My Turn: ${myTurn}`);
      }
    } else {
      // 本地模式或AI模式：总是我的回合
      setIsMyTurn(true);
    }
  }, [gameMode, playerColor, currentPlayer]);

  // 显示当前状态（调试）
  useEffect(() => {
    if (debug) {
      console.log("Current state:");
      console.table({
        gameMode,
        role,
        playerColor,
        currentPlayer,
        isMyTurn,
        peerIP
      });
    }
  }, [gameMode, role, playerColor, currentPlayer, isMyTurn]);

  // 检查是否需要AI移动
  useEffect(() => {
    if (gameMode === 'ai' && currentPlayer === 'white' && !winner) {
      // 只有在未请求AI移动且AI未处理时才触发
      if (!aiMoveRequested && !aiProcessing.current) {
        setAiMoveRequested(true);
      }
    }
  }, [gameMode, currentPlayer, winner, board, aiMoveRequested]);

  // AI移动逻辑
  useEffect(() => {
    const fetchAIMove = async () => {
      if (!aiMoveRequested || aiProcessing.current) return;
      
      aiProcessing.current = true;
      const abortController = new AbortController();
      
      try {
        // Convert board to numeric format for AI
        const aiBoard = board.map(row => 
          row.map(cell => {
            if (cell === 'black') return 1;
            if (cell === 'white') return -1;
            return 0;
          })
        );
    
        const response = await fetch(`${BASE_URL}/ai/move`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ board: aiBoard, player: -1 }),
          signal: abortController.signal
        });
    
        if (abortController.signal.aborted) return;
    
        const moveData = await response.json();
        const aiRow = moveData.row;
        const aiCol = moveData.col;
        console.log(`[FRONTEND] AI Move: row=${aiRow}, col=${aiCol}`);
        console.log(`board:`, board);
        console.log(`currentPlayer:`, currentPlayer);
        
        const latestValidMoves = getValidMoves(board, currentPlayer);
        console.log(`[FRONTEND] Latest Valid Moves:`, latestValidMoves);
        // 验证AI移动是否有效
        if (aiRow !== null && aiCol !== null && 
            latestValidMoves.some(([r, c]) => r === aiRow && c === aiCol)) {
          
          const result = GameHandlers[gameMode].handleMove(board, aiRow, aiCol, currentPlayer);
          if (!result) return;
    
          // 设置翻转动画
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
            aiProcessing.current = false;
            setAiMoveRequested(false);
          }, 300);
        } else {
          // 无效移动，切换回合
          setCurrentPlayer('black');
          aiProcessing.current = false;
          setAiMoveRequested(false);
        }
    
      } catch (error) {
        if (error.name !== 'AbortError') {
          alert("AI server is not responding. Please try again later.");
        }
        aiProcessing.current = false;
        setAiMoveRequested(false);
      }
    };
    
    if (aiMoveRequested) {
      fetchAIMove();
    }
  }, [aiMoveRequested, gameMode, currentPlayer, winner, board, setBoard, setScores, setCurrentPlayer]); 

  // 处理玩家点击
  const handleCellClick = (row, col) => {
    if (
      board[row][col] !== null || 
      winner || 
      !validMoves.some(([r, c]) => r === row && c === col) ||
      (gameMode === 'online' && !isMyTurn)
    ) {
      if (debug) {
        console.log("Click rejected:");
        console.log(`Cell: row=${row}, col=${col} - value=${board[row][col]}`);
        console.log(`Winner: ${winner ? 'exists' : 'none'}`);
        console.log(`Valid Move: ${validMoves.some(([r, c]) => r === row && c === col)}`);
        console.log(`Online Mode: ${gameMode === 'online'}`);
        console.log(`My Turn: ${isMyTurn}`);
      }
      return;
    }
    
    const handler = GameHandlers[gameMode];
    const result = handler.handleMove(board, row, col, currentPlayer);
    
    if (!result) return;

    if (gameMode === 'online' && socket) {
      console.log(`[FRONTEND] Sending move: row=${row}, col=${col}, player=${currentPlayer}`);
      
      // 发送移动消息
      socket.emit('send_move', {
        row: row,
        col: col
      });
    }

    // 设置翻转动画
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
      setCurrentPlayer(result.nextPlayer);
    }, 300);
  };

  return (
    <div className="board-container">
      <h2>Current Player: {currentPlayer}</h2>
      
      {gameMode === 'online' && playerColor && (
        <div>
          <h3>You are: {playerColor} ({role})</h3>
          <h3>Status: {isMyTurn ? 'Your turn' : 'Opponent\'s turn'}</h3>
        </div>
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
                  disabled={gameMode === 'online' && !isMyTurn}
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