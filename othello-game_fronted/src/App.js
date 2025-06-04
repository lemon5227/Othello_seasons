import React, { useState, useEffect } from "react";
import Board from "./components/Board";
import Controls from "./components/Controls";
import GameMode from "./components/GameMode";
import { initializeBoard } from "./components/gameLogic";
import "./App.css";
import io from 'socket.io-client';
import { BASE_URL } from './config';
import flowerImg from './assets/flower.png';
import leafImg from './assets/leaf.png';
import snowImg from './assets/snowflake.png';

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
  const [season, setSeason] = useState('summer');
  const [serverStatus, setServerStatus] = useState('not_started'); // 'not_started', 'starting', 'listening'

  // 重置游戏功能
  const resetGame = () => {
    const newBoard = initializeBoard();
    setBoard(newBoard);
    setCurrentPlayer('black');
    setScores({ black: 2, white: 2 });
    
    if (gameMode === 'online' && socket) {
      socket.emit('send_reset');
    }
  };
  

  // 启动服务器监听
  const startServer = () => {
    if (socket) {
      setServerStatus('starting');
      socket.emit('start_server');
    }
  };

  // 模式选择后自动初始化
  useEffect(() => {
    if (gameMode) {
      if (gameMode === 'online') {
        setShowOnlineSetup(true);
        
        const newSocket = io(`${BASE_URL}`, {
          transports: ['websocket'],
          reconnection: true,
        });
        setSocket(newSocket);
        
        // 监听来自后端的各种事件
        newSocket.on('local_ip', (data) => {
          setLocalIP(data.ip);
        });

        newSocket.on('server_started', (data) => {
          setServerStatus('listening');
          console.log('Server started with IP:', data.ip);
          console.log('Server listening for connections...');
        });

        newSocket.on('server_error', (data) => {
          alert(`Server start failed: ${data.message}`);
          setServerStatus('not_started');
        });

        newSocket.on('client_connected', (data) => {
          console.log('Client connected:', data.client_ip);
          setServerStatus('connected');
        });

        newSocket.on('connection_established', (data) => {
          console.log('Connected to server:', data.server_ip);
          setShowOnlineSetup(false);
          const newBoard = initializeBoard();
          setBoard(newBoard);
          if (role === 'server') {
            setCurrentPlayer('black');
          } else {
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
        // 非在线模式：重置状态
        const newBoard = initializeBoard();
        setBoard(newBoard);
        setCurrentPlayer('black');
        setScores({ black: 2, white: 2 });
        setShowOnlineSetup(false); // 确保不显示在线设置
      }
    }
  }, [gameMode]);

  // 开始在线游戏
  const startOnlineGame = () => {
    if (socket) {
      if (role === 'client' && !peerIP) {
        alert('Please enter server IP address');
        return;
      }
      
      if (role === 'client') {
        socket.emit('connect_to_server', {
          server_ip: peerIP
        });
      } else {
        // 服务器模式已经在后端启动监听
        // 等待客户端连接
      }
    }
  };

  // 取消在线模式处理
  const handleCancelOnline = () => {
    if (socket) {
      if (role === 'server' && serverStatus !== 'not_started') {
        socket.emit('stop_server');
      }
      socket.disconnect();
      setSocket(null);
    }
    setGameMode(null);
    setShowOnlineSetup(false);
    setPeerIP('');
    setServerStatus('not_started');
  };

  // 返回模式选择
  const handleBackToMode = () => {
    if (socket) {
      if (role === 'server' && serverStatus !== 'not_started') {
        socket.emit('stop_server');
      }
      socket.disconnect();
      setSocket(null);
    }
    setShowOnlineSetup(false);
    setPeerIP('');
    setServerStatus('not_started');
    setGameMode(null);
    resetGame();
  };

  const renderServerStatus = () => {
    switch (serverStatus) {
      case 'not_started':
        return <span>Server not started</span>;
      case 'starting':
        return <span className="status-info">Starting server...</span>;
      case 'listening':
        return <span className="status-success">Server listening on {localIP}</span>;
      case 'connected':
        return <span className="status-connected">Client connected!</span>;
      default:
        return null;
    }
  };

  useEffect(() => {
    const canvas = document.getElementById('falling-elements');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let width = canvas.width = window.innerWidth;
    let height = canvas.height = window.innerHeight;

    // Choix de l’image selon la saison
    let img = new window.Image();
    if (season === 'summer' || season === 'spring') img.src = flowerImg;
    else if (season === 'autumn') img.src = leafImg;
    else img.src = snowImg;

    const elements = [];
    const elementCount = 40;
    for (let i = 0; i < elementCount; i++) {
      elements.push({
        x: Math.random() * width,
        y: Math.random() * height,
        speed: 1 + Math.random() * 2,
        size: 32 + Math.random() * 32,
        angle: Math.random() * 2 * Math.PI,
        angularSpeed: (Math.random() - 0.5) * 0.02
      });
    }

    let animationId;
    function animate() {
      ctx.clearRect(0, 0, width, height);
      for (let el of elements) {
        el.y += el.speed;
        el.angle += el.angularSpeed;
        if (el.y > height) {
          el.y = -el.size;
          el.x = Math.random() * width;
        }
        ctx.save();
        ctx.translate(el.x, el.y);
        ctx.rotate(el.angle);
        ctx.drawImage(img, -el.size / 2, -el.size / 2, el.size, el.size);
        ctx.restore();
      }
      animationId = requestAnimationFrame(animate);
    }

    img.onload = animate;

    function handleResize() {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    }
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      cancelAnimationFrame(animationId);
      ctx.clearRect(0, 0, width, height);
    };
  }, [season]);

  return (
    <div className={`App season-${season}`}>
      <canvas id="falling-elements"></canvas>
      <img src="logo_othello.png" alt="Logo Othello" className="logo"></img>
      <h1>Nature's Othello</h1>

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
        <div className="online-setup">
          <h2>Online Game Setup</h2>
          
          <div className="ip-info">
            <label>Your IP: <strong>{localIP}</strong></label>
          </div>
          
          {role === 'client' && (
            <div>
              <label>Server IP Address:</label>
              <input 
                type="text"
                value={peerIP}
                onChange={(e) => setPeerIP(e.target.value)}
                placeholder="Enter server IP"
              />
            </div>
          )}
          
          <div className="role-selection">
            <h3>Select your role:</h3>
            <div className="role-buttons">
              <button 
                className={`role-btn ${role === 'server' ? 'selected' : ''}`}
                onClick={() => setRole('server')}
              >
                Server
              </button>
              <button 
                className={`role-btn ${role === 'client' ? 'selected' : ''}`}
                onClick={() => setRole('client')}
              >
                Client
              </button>
            </div>
          </div>
          
          {role === 'server' && (
            <div className="server-controls">
              <button 
                className="server-button"
                onClick={startServer}
                disabled={serverStatus !== 'not_started'}
              >
                Start Server
              </button>
              <div className="server-status">
                {renderServerStatus()}
              </div>
            </div>
          )}
          
          {role === 'server' ? (
            <div className="connection-status">
              {serverStatus === 'listening' && (
                <p>Waiting for client connection...</p>
              )}
            </div>
          ) : (
            <button 
              className="connect-button"
              onClick={startOnlineGame}
              disabled={role === 'server' || !peerIP}
            >
              Connect to Server
            </button>
          )}
          
          <button className="cancel-button" onClick={handleCancelOnline}>
            Cancel
          </button>
        </div>
      ) : (
        <>
          <button className="back-button" onClick={handleBackToMode}>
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
          
          <Controls
            board={board}
            currentPlayer={currentPlayer}
            setBoard={setBoard}
            setScores={setScores}
            setCurrentPlayer={setCurrentPlayer}
            onReset={resetGame}
            gameMode={gameMode}
          />
        </>
      )}
    </div>
  );
}

export default App;