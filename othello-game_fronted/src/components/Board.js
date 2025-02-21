import React, { useState, useEffect, useCallback, useMemo } from 'react';
import Cell from './Cell';
import '../styles/Board.css';

const Board = () => {
  const initialBoard = Array(8).fill(null).map(() => Array(8).fill(null));
  initialBoard[3][3] = 'white';
  initialBoard[3][4] = 'black';
  initialBoard[4][3] = 'black';
  initialBoard[4][4] = 'white';

  const [board, setBoard] = useState(initialBoard);
  const [currentPlayer, setCurrentPlayer] = useState('black');
  const [blackScore, setBlackScore] = useState(2);
  const [whiteScore, setWhiteScore] = useState(2);
  const [validMoves, setValidMoves] = useState([]);
  const [winner, setWinner] = useState(null);

  // 使用 useMemo 缓存 directions 数组
  const directions = useMemo(() => [
    [-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [-1, 1], [1, -1], [1, 1]
  ], []);

  // 使用 useCallback 来缓存 getValidMoves，只有在 board 或 currentPlayer 变化时才会重新创建
  const getValidMoves = useCallback((player, boardState) => {
    let moves = [];

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        if (boardState[row][col] !== null) continue;

        for (let [dx, dy] of directions) {
          let x = row + dx;
          let y = col + dy;
          let foundOpponent = false;

          while (x >= 0 && x < 8 && y >= 0 && y < 8 && boardState[x][y] !== null && boardState[x][y] !== player) {
            foundOpponent = true;
            x += dx;
            y += dy;
          }

          if (foundOpponent && x >= 0 && x < 8 && y >= 0 && y < 8 && boardState[x][y] === player) {
            moves.push([row, col]);
            break;
          }
        }
      }
    }

    return moves;
  }, [directions]);  // directions 不变，其他依赖项是 board 和 currentPlayer


  useEffect(() => {
    const moves = getValidMoves(currentPlayer, board);
    setValidMoves(moves);
  }, [board, currentPlayer, getValidMoves]);
  
  useEffect(() => {
    if (validMoves.length === 0) {
      const opponent = currentPlayer === 'black' ? 'white' : 'black';
      const opponentMoves = getValidMoves(opponent, board);
  
      if (opponentMoves.length === 0) {
        // 双方都无有效移动，计算最终得分
        if (blackScore > whiteScore) {
          setWinner('Black Wins!');
        } else if (whiteScore > blackScore) {
          setWinner('White Wins!');
        } else {
          setWinner('It\'s a Tie!');
        }
      } else {
        setCurrentPlayer(opponent); // 让对手继续走
      }
    }
  }, [validMoves, currentPlayer, board, getValidMoves, blackScore, whiteScore]);

  useEffect(() => {
    if (winner) {
      startFireworks();
    }
  }, [winner]);
  

  const handleCellClick = (row, col) => {
    if (board[row][col] !== null) return;

    let newBoard = board.map(row => [...row]);
    let flippedCells = [];

    directions.forEach(([dx, dy]) => {
      let flipped = [];
      let x = row + dx;
      let y = col + dy;

      while (x >= 0 && x < 8 && y >= 0 && y < 8 && newBoard[x][y] !== null && newBoard[x][y] !== currentPlayer) {
        flipped.push([x, y]);
        x += dx;
        y += dy;
      }

      if (flipped.length > 0 && x >= 0 && x < 8 && y >= 0 && y < 8 && newBoard[x][y] === currentPlayer) {
        flippedCells.push(...flipped);
      }
    });

    if (flippedCells.length === 0) return;


    // mark the cells to be flipped
    setBoard(prevBoard => {
      let tempBoard = prevBoard.map(row => [...row]);
      flippedCells.forEach(([fx, fy]) => {
        tempBoard[fx][fy] = 'flipping'; // mark as flipping in the temp board
      });
      return tempBoard;
    });

    //filp the cells after 300ms
    setTimeout(() => {
      setBoard(prevBoard => {
        let updatedBoard = prevBoard.map(row => [...row]);
        flippedCells.forEach(([fx, fy]) => {
          updatedBoard[fx][fy] = currentPlayer;
        });

        updatedBoard[row][col] = currentPlayer;
        return updatedBoard;

      });
      
      setCurrentPlayer(currentPlayer === 'black' ? 'white' : 'black');
      calculateScore(newBoard);
    }, 300);
  };

  const calculateScore = (newBoard) => {
    let black = 0;
    let white = 0;

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        if (newBoard[row][col] === 'black') black++;
        if (newBoard[row][col] === 'white') white++;
      }
    }

    setBlackScore(black);
    setWhiteScore(white);
  };

  const startFireworks = () => {
    const canvas = document.getElementById("fireworks");
    const ctx = canvas.getContext("2d");
  
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  
    let particles = [];
  
    function Particle(x, y, color, velocity) {
      this.x = x;
      this.y = y;
      this.color = color;
      this.velocity = velocity;
      this.alpha = 1;
  
      this.update = () => {
        this.velocity.y += 0.02; // 模拟重力
        this.x += this.velocity.x;
        this.y += this.velocity.y;
        this.alpha -= 0.01; // 渐隐
      };
  
      this.draw = () => {
        ctx.globalAlpha = this.alpha;
        ctx.fillStyle = this.color;
        ctx.beginPath();
        ctx.arc(this.x, this.y, 3, 0, Math.PI * 2);
        ctx.fill();
      };
    }
  
    function createFirework(x, y) {
      const colors = ["#ff0000", "#ff7300", "#ffeb00", "#0aff00", "#00bfff", "#9900ff"];
      for (let i = 0; i < 50; i++) {
        const angle = Math.random() * Math.PI * 2;
        const speed = Math.random() * 5;
        const velocity = {
          x: Math.cos(angle) * speed,
          y: Math.sin(angle) * speed,
        };
        particles.push(new Particle(x, y, colors[Math.floor(Math.random() * colors.length)], velocity));
      }
    }
  
    function animate() {
      ctx.fillStyle = "rgba(0, 0, 0, 0.1)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      
      particles.forEach((particle, index) => {
        particle.update();
        particle.draw();
        if (particle.alpha <= 0) {
          particles.splice(index, 1);
        }
      });
  
      requestAnimationFrame(animate);
    }
  
    // 生成烟花
    for (let i = 0; i < 5; i++) {
      setTimeout(() => {
        createFirework(Math.random() * canvas.width, Math.random() * canvas.height * 0.6);
      }, i * 500);
    }
  
    animate();
  
    // 3秒后清除烟花
    setTimeout(() => {
      particles = [];
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }, 3000);
  };
  

  return (
    <div className="board-container">
      <h2>Current Player: {currentPlayer}</h2>
      <h3>Black: {blackScore} - White: {whiteScore}</h3>

      <div className="column-labels">
        <div className="corner-space"></div>
        {["A", "B", "C", "D", "E", "F", "G", "H"].map((label, index) => (
          <div key={index} className="column-label">{label}</div>
        ))}
      </div>

      <div className="board-wrapper">
        <div className="row-labels">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((label, index) => (
            <div key={index} className="row-label">{label}</div>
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

      {/* add winner pop up */}
      {winner && (
        <div className='winner-popup'>
          <canvas id='fireworks'></canvas>
          <div className='winner-box'>
            <h2>{winner}</h2>
            <button onClick={()=> window.location.reload()}>Restart</button>
            </div>
        </div>
      )}
    </div>
  );
};

export default Board;
