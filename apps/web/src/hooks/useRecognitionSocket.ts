import { useCallback, useEffect, useRef } from 'react';
import { WS_URL } from '../services/api';
import { useLoopStore } from '../stores/useLoopStore';
import type { RecognitionMessage } from '../types/loop';

export function useRecognitionSocket(active: boolean) {
  const wsRef = useRef<WebSocket | null>(null);
  const seqRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);
  const pingTimerRef = useRef<number | null>(null);

  const setWsConnected = useLoopStore((s) => s.setWsConnected);
  const setRecognitionUpdate = useLoopStore((s) => s.setRecognitionUpdate);
  const updateMetrics = useLoopStore((s) => s.updateMetrics);

  const connect = useCallback(() => {
    if (!active) return;
    if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) {
      return;
    }

    const ws = new WebSocket(`${WS_URL}/ws/recognition`);
    ws.binaryType = 'arraybuffer';
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
      pingTimerRef.current = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping', clientTs: performance.now() }));
        }
      }, 4000);
    };

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(String(evt.data)) as RecognitionMessage;
        if (msg.type === 'pong' && typeof msg.clientTs === 'number') {
          updateMetrics({ wsRttMs: Math.round(performance.now() - msg.clientTs) });
        } else if (msg.type === 'prediction' || msg.type === 'status') {
          if (msg.state) {
            setRecognitionUpdate({
              state: msg.state,
              gloss: msg.gloss ?? null,
              score: msg.modelScore ?? 0,
              isNewConfirmation: Boolean(msg.isNewConfirmation),
              topCandidates: msg.topCandidates,
              inferenceMs: msg.inferenceMs,
              modelVersion: msg.modelVersion,
              queueSize: msg.queueSize,
            });
          }
        }
      } catch {
        // ignore malformed message
      }
    };

    ws.onclose = () => {
      setWsConnected(false);
      if (pingTimerRef.current) {
        clearInterval(pingTimerRef.current);
        pingTimerRef.current = null;
      }
      if (active) {
        setRecognitionUpdate({
          state: 'RECONNECTING',
          gloss: null,
          score: 0,
          isNewConfirmation: false,
        });
        reconnectTimerRef.current = window.setTimeout(connect, 1500);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  }, [active, setRecognitionUpdate, setWsConnected, updateMetrics]);

  useEffect(() => {
    if (active) {
      connect();
    } else {
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (pingTimerRef.current) clearInterval(pingTimerRef.current);
      wsRef.current?.close();
      wsRef.current = null;
      setWsConnected(false);
    }
    return () => {
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (pingTimerRef.current) clearInterval(pingTimerRef.current);
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [active, connect, setWsConnected]);

  const sendLandmarks = useCallback(
    (features: Float32Array, hasHands: boolean, timestampMs: number) => {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN) return false;
      // Drop frame if socket send buffer is backed up (> 8 KB)
      if (ws.bufferedAmount > 8192) {
        updateMetrics({ droppedFrames: useLoopStore.getState().metrics.droppedFrames + 1 });
        return false;
      }

      seqRef.current += 1;
      const buf = new ArrayBuffer(12 + 134 * 4);
      const header = new Uint32Array(buf, 0, 3);
      header[0] = seqRef.current;
      header[1] = timestampMs >>> 0;
      header[2] = hasHands ? 1 : 0;
      const body = new Float32Array(buf, 12, 134);
      body.set(features);
      ws.send(buf);
      return true;
    },
    [updateMetrics]
  );

  const resetBuffer = useCallback(() => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'reset' }));
    }
  }, []);

  return { sendLandmarks, resetBuffer };
}
