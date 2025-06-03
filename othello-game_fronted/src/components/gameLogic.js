// src/gamelogic/gamelogic.js
export const initializeBoard = () => {
  const board = Array(8).fill(null).map(() => Array(8).fill(null));
  board[3][3] = 'white';
  board[3][4] = 'black';
  board[4][3] = 'black';
  board[4][4] = 'white';
  return board;
};

const directions = [
  [-1, 0], [1, 0], [0, -1], [0, 1],
  [-1, -1], [-1, 1], [1, -1], [1, 1]
];

export const getValidMoves = (board, player) => {
  const moves = new Set();
  const directions = [
    [-1, 0], [1, 0], [0, -1], [0, 1],
    [-1, -1], [-1, 1], [1, -1], [1, 1]
  ];

  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      if (board[row][col] !== null) continue;

      for (const [dx, dy] of directions) {
        let x = row + dx;
        let y = col + dy;
        let foundOpponent = false;

        // 只检查对手棋子路径
        while (
          x >= 0 && x < 8 &&
          y >= 0 && y < 8 &&
          board[x][y] !== null &&
          board[x][y] !== player
        ) {
          foundOpponent = true;
          x += dx;
          y += dy;
        }

        // 确认路径末端是己方棋子且中间有对手棋子
        if (
          foundOpponent &&
          x >= 0 && x < 8 &&
          y >= 0 && y < 8 &&
          board[x][y] === player
        ) {
          moves.add(`${row},${col}`);
          break;
        }
      }
    }
  }

  return Array.from(moves).map(pos => {
    const [row, col] = pos.split(',').map(Number);
    return [row, col];
  });
};

export const makeMove = (board, row, col, player) => {
  if (board[row][col] !== null) return null;

  const newBoard = board.map(row => [...row]);
  let flippedCells = [];

  directions.forEach(([dx, dy]) => {
    let x = row + dx;
    let y = col + dy;
    const tempFlip = [];

    while (x >= 0 && x < 8 && y >= 0 && y < 8 && 
           newBoard[x][y] !== null && newBoard[x][y] !== player) {
      tempFlip.push([x, y]);
      x += dx;
      y += dy;
    }

    if (x >= 0 && x < 8 && y >= 0 && y < 8 && newBoard[x][y] === player) {
      flippedCells.push(...tempFlip);
    }
  });

  if (flippedCells.length === 0) return null;

  flippedCells.forEach(([x, y]) => {
    newBoard[x][y] = player;
  });
  newBoard[row][col] = player;

  return { newBoard, flippedCells };
};

export const calculateScore = (board) => {
  let black = 0, white = 0;
  board.forEach(row => row.forEach(cell => {
    if (cell === 'black') black++;
    if (cell === 'white') white++;
  }));
  return { black, white };
};

export const checkGameEnd = (board, currentPlayer) => {
  const currentMoves = getValidMoves(board, currentPlayer);
  if (currentMoves.length > 0) return false;

  const opponent = currentPlayer === 'black' ? 'white' : 'black';
  return getValidMoves(board, opponent).length === 0;
};

export const GameHandlers = {
  local: {
    handleMove: (board, row, col, currentPlayer) => {
      const moveResult = makeMove(board, row, col, currentPlayer);
      if (!moveResult) return null;

      return {
        newBoard: moveResult.newBoard,
        nextPlayer: currentPlayer === 'black' ? 'white' : 'black',
        flippedCells: moveResult.flippedCells
      };
    }
  },
  ai: {
    handleMove: (board, row, col, currentPlayer) => {
      const moveResult = makeMove(board, row, col, currentPlayer);
      if (!moveResult) return null;
      
      return {
        newBoard: moveResult.newBoard,
        nextPlayer: currentPlayer === 'black' ? 'white' : 'black',
        flippedCells: moveResult.flippedCells
      };
    }
  },
  online: {
    handleMove: (board, row, col, currentPlayer) => {
      const moveResult = makeMove(board, row, col, currentPlayer);
      if (!moveResult) return null;

      return {
        newBoard: moveResult.newBoard,
        nextPlayer: currentPlayer === 'black' ? 'white' : 'black',
        flippedCells: moveResult.flippedCells
      };
    }
  }
};