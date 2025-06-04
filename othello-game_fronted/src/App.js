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
  const [season, setSeason] = useState('summer');
  const [serverStatus, setServerStatus] = useState('not_started'); // 'not_started', 'starting', 'listening', 'connected'
  const [connectionStatus, setConnectionStatus] = useState('disconnected'); // 'disconnected', 'connecting', 'connected'

  // 重置游戏功能
  const resetGame = () => {
    const newBoard = initializeBoard();
    setBoard(newBoard);
    
    // 在线模式：根据角色设置当前玩家
    if (gameMode === 'online') {
      if (role === 'server') {
        setCurrentPlayer('black');
      } else {
        setCurrentPlayer('white');
      }
    } else {
      // 本地模式，黑子先行
      setCurrentPlayer('black');
    }
    
    setScores({ black: 2, white: 2 });
    
    if (gameMode === 'online' && socket) {
      socket.emit('send_reset');
    }
  };

  // 启动服务器监听
  const startServer = () => {
    if (socket && role === 'server') {
      setServerStatus('starting');
      socket.emit('start_server');
      
      // 预设置服务器为黑子先手
      setCurrentPlayer('black');
    }
  };

  const handleConnectionEstablished = (data) => {
    console.log('Connection established with server:', data.server_ip);
    setShowOnlineSetup(false);
    const newBoard = initializeBoard();
    setBoard(newBoard);
    
    // 根据角色设置玩家颜色
    if (role === 'server') {
      setCurrentPlayer('black'); // 服务器为黑子
    } else {
      setCurrentPlayer('white'); // 客户端为白子
    }
    
    setScores({ black: 2, white: 2 });
    setConnectionStatus('connected');
  };

  // 模式选择后自动初始化
  useEffect(() => {
    if (gameMode) {
      if (gameMode === 'online') {
        setShowOnlineSetup(true);
        setConnectionStatus('disconnected');
        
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
          setConnectionStatus('disconnected');
        });

        newSocket.on('client_connected', (data) => {
          console.log('Client connected:', data.client_ip);
          setServerStatus('connected');
          
          // 设置黑子先手
          if (role === 'server') {
            setCurrentPlayer('black');
          }
        });

        newSocket.on('connection_established', handleConnectionEstablished);
        
        newSocket.on('connection_failed', (data) => {
          alert(`Connection failed: ${data.message}`);
          setConnectionStatus('disconnected');
        });
        
        newSocket.on('connection_error', (data) => {
          alert(`Connection error: ${data.message}`);
          setConnectionStatus('disconnected');
        });
        
        newSocket.on('opponent_move', (data) => {
          console.log('Received opponent move:', data);
        });
        
        newSocket.on('opponent_reset', (data) => {
          console.log('Opponent reset the game');
          resetGame();
        });
        
        newSocket.on('game_started', (data) => {
          console.log('Game started with player:', data.player);
          setCurrentPlayer('black');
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
  }, [gameMode, role]);

  // 开始在线游戏
  const startOnlineGame = () => {
    if (socket) {
      if (role === 'client' && !peerIP) {
        alert('Please enter server IP address');
        return;
      }
      
      if (role === 'client') {
        setConnectionStatus('connecting');
        socket.emit('set_game_session', {
          role: role,
          opponent_ip: peerIP
        });
      } else if (role === 'server') {
        // 服务器模式启动服务器
        startServer();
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
    setConnectionStatus('disconnected');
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
    setConnectionStatus('disconnected');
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

  // 渲染在线设置UI
  const renderOnlineSetup = () => (
    <div className="online-setup">
      <h2>Online Game Setup</h2>
      
      <div className="ip-info">
        <label>Your IP: <strong>{localIP}</strong></label>
      </div>
      
      {role === 'client' && (
        <div className="server-input">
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
            <p className="waiting-message">Waiting for client connection...</p>
          )}
        </div>
      ) : (
        <button 
          className="connect-button"
          onClick={startOnlineGame}
          disabled={!peerIP || connectionStatus === 'connecting'}
        >
          {connectionStatus === 'connecting' ? 'Connecting...' : 'Connect to Server'}
        </button>
      )}
      
      <button className="cancel-button" onClick={handleCancelOnline}>
        Cancel
      </button>
    </div>
  );

  return (
    <div className={`App season-${season}`}>
      <div className="logo-container">
        <img src="logo_othello.png" alt="Logo Othello" className="logo"></img>
      </div>
      <h1 className="game-title">Nature's Othello</h1>

      <div className="season-select">
        <label style={{ fontWeight: 'bold' }}>Season:</label>
        <select 
          value={season} 
          onChange={e => setSeason(e.target.value)}
          className="season-dropdown"
        >
          <option value="summer">☀️ Summer</option>
          <option value="autumn">🍂 Autumn</option>
          <option value="winter">❄️ Winter</option>
          <option value="spring">🌸 Spring</option>
        </select>
      </div>

      {!gameMode ? (
        <GameMode onSelectMode={setGameMode} />
      ) : showOnlineSetup ? (
        renderOnlineSetup()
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