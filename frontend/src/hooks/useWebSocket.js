import { useState, useEffect, useRef } from 'react';
import { WS_URL } from '../config';

export function useWebSocket(onMessage) {
  const wsRef = useRef(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(WS_URL);

      ws.onopen = () => setConnected(true);

      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        onMessage(data);
      };

      ws.onclose = () => {
        setConnected(false);
        setTimeout(connect, 3000);
      };

      ws.onerror = () => setConnected(false);

      wsRef.current = ws;
    };

    connect();
    return () => wsRef.current?.close();
  }, [onMessage]);

  return { connected };
}
