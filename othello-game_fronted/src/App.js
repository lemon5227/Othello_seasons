import React, { useState, useEffect } from "react";
import Board from "./components/Board";
import Controls from "./components/Controls";
import GameMode from "./components/GameMode";
import { initializeBoard } from "./components/gameLogic";
import "./App.css";
import io from 'socket.io-client';
import { BASE_URL } from './config';

function App() {
  const [gameMode, setGameMode] = useState(null);
  const [board, setBoard] = useState(initializeBoard());
  const [currentPlayer, setCurrentPlayer] = useState('black');
  const [scores, setScores] = useState({ black: 2, white: 2 });
  const [socket, setSocket] = useState(null);
  const [showOnlineSetup, setShowOnlineSetup] = useState(false);
  const [localIP, setLocalIP] = useState('');
  const [peerIP, setPeerIP] = useState('');
  const [role, setRole] = useState('client');
  const [season, setSeason] = useState('summer'); // Ajoute l'état saison

  // 重置功能
  const resetGame = () => {
    const newBoard = initializeBoard();
    setBoard(newBoard);
    setCurrentPlayer('black');
    setScores({ black: 2, white: 2 });
    
    // 通知对手重置（如果是在线模式）
    if (gameMode === 'online' && socket) {
      socket.emit('send_reset');
    }
  };
  

  // 模式选择后自动初始化
  useEffect(() => {
    if (gameMode) {
      if (gameMode === 'online') {
        setShowOnlineSetup(true);
        
        // 初始化Socket连接
        const newSocket = io(`${BASE_URL}`, {
          transports: ['websocket'],
          reconnection: true,
        });
        setSocket(newSocket);
        
        // 设置事件监听器
        newSocket.on('local_ip', (data) => {
          setLocalIP(data.ip);
        });


        
        newSocket.on('connection_established', (data) => {
          console.log('Connected to opponent:', data.opponent_ip);
          setShowOnlineSetup(false);
          const newBoard = initializeBoard();
          setBoard(newBoard);
          if (role === 'server') {
            setCurrentPlayer('black');
          }else {
            setCurrentPlayer('white');
          }
          setScores({ black: 2, white: 2 });
        });
        
        newSocket.on('connection_failed', (data) => {
          alert(data.message);
        });
        
        newSocket.on('connection_error', (data) => {
          alert(data.message);
        });
        
        newSocket.on('opponent_move', (data) => {
          console.log('Received opponent move:', data);
        });
        
        newSocket.on('opponent_reset', (data) => {
          console.log('Opponent reset the game');
          resetGame();
        });
        
        return () => {
          newSocket.disconnect();
        };
      } else {
        const newBoard = initializeBoard();
        setBoard(newBoard);
        setCurrentPlayer('black');
        setScores({ black: 2, white: 2 });
      }
    }
  }, [gameMode]);

  // 开始在线游戏
  const startOnlineGame = () => {
    if (socket) {
      socket.emit('set_game_session', {
        role: role,
        opponent_ip: peerIP
      });

      if(role === 'server') {
        setCurrentPlayer('black');
      }else {
        setCurrentPlayer('white');
      }
    }
  };

  return (
    <div className={`App season-${season}`}>
      <img src="logo_othello.png" alt="Logo Othello" class="logo"></img>
      <h1>Nature's Othello</h1>

      {/* Sélecteur de saison moderne */}
      <div className="season-select">
        <label style={{ fontWeight: 'bold' }}>Saison :</label>
        <select value={season} onChange={e => setSeason(e.target.value)}>
          <option value="summer">☀️ Été</option>
          <option value="autumn">🍂 Automne</option>
          <option value="winter">❄️ Hiver</option>
          <option value="spring">🌸 Printemps</option>
        </select>
      </div>

      {!gameMode ? (
        <GameMode onSelectMode={setGameMode} />
      ) : showOnlineSetup ? (
        // 在线模式设置对话框
        <div className="online-setup">
          <h2>Online Game Setup</h2>
          <div>
            <label>Your IP: {localIP}</label>
          </div>
          <div>
            <label>Opponent's IP:</label>
            <input 
              type="text"
              value={peerIP}
              onChange={(e) => setPeerIP(e.target.value)}
              placeholder="Enter opponent IP"
            />
          </div>
          <div className="role-selection">
            <h3>Select your role:</h3>
            <button 
              className={role === 'server' ? 'selected' : ''}
              onClick={() => setRole('server')}
            >
              Server (First move: black)
            </button>
            <button 
              className={role === 'client' ? 'selected' : ''}
              onClick={() => setRole('client')}
            >
              Client (Second move: white)
            </button>
          </div>
          <button 
            onClick={startOnlineGame}
            disabled={!peerIP}
          >
            Start Game
          </button>
          <button onClick={() => setGameMode(null)}>
            Cancel
          </button>
        </div>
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
            socket={socket}
            peerIP={peerIP}
            role={role}
          />
          
          {/* 保留Controls组件，包含语音识别和重置按钮 */}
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