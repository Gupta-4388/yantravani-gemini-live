import { useCallback, useEffect, useRef, useState } from 'react';
import { AudioEngine, NoiseLevel } from '../audio/AudioEngine';
import type {
  AuditMutationRow,
  Citation,
  FloorState,
  PendingAction,
  ProviderInfo,
  ToolTiming,
  TranscriptBubble,
} from '../types';

export type ConnectionState = 'disconnected' | 'connecting' | 'connected' | 'error';

const WAVE_BARS = 28;
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://127.0.0.1:8000/ws/live';

function nowTimeLabel(): string {
  return new Date().toLocaleTimeString('en-IN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function appendChunkText(existing: string, chunk: string): string {
  if (!existing) return chunk.trimStart();
  if (!chunk) return existing;
  const needsSpace =
    !/\s$/.test(existing) && !/^\s/.test(chunk) && !/^[,.;:!?)]/.test(chunk);
  return needsSpace ? `${existing} ${chunk}` : `${existing}${chunk}`;
}

export function useYantraVani() {
  const [connectionState, setConnectionState] = useState<ConnectionState>('disconnected');
  const [micActive, setMicActive] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isResetting, setIsResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const [provider, setProvider] = useState<ProviderInfo | null>(null);
  const [floorState, setFloorState] = useState<FloorState>({
    machines: [],
    spare_parts: [],
    work_orders: [],
    pending_actions: [],
    audit_mutations: [],
  });

  const [firstAudioMs, setFirstAudioMs] = useState<number | null>(null);
  const [lastToolTiming, setLastToolTiming] = useState<ToolTiming | null>(null);
  const [noiseLevel, setNoiseLevelState] = useState<NoiseLevel>('OFF');
  const [bargeInFlash, setBargeInFlash] = useState(false);
  const [waveform, setWaveform] = useState<number[]>(() => Array(WAVE_BARS).fill(0.06));
  const [sessionSeconds, setSessionSeconds] = useState(0);

  const [bubbles, setBubbles] = useState<TranscriptBubble[]>([]);
  const [citations, setCitations] = useState<Citation[]>([]);
  const [citationQuery, setCitationQuery] = useState<string>('');
  const [expandedTerms, setExpandedTerms] = useState<string[]>([]);
  const [liveMutations, setLiveMutations] = useState<AuditMutationRow[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const audioRef = useRef<AudioEngine | null>(null);
  const activeUserIdRef = useRef<string | null>(null);
  const activeModelIdRef = useRef<string | null>(null);
  const bargeTimerRef = useRef<number | null>(null);
  const queuedTextRef = useRef<string[]>([]);

  const hydrateState = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/state`);
      if (!res.ok) return;
      const data = (await res.json()) as FloorState;
      setFloorState(data);
      if (data.provider) setProvider(data.provider);
      setLiveMutations(data.audit_mutations ?? []);
    } catch {
      // Backend might still be starting
    }
  }, []);

  useEffect(() => {
    void hydrateState();
  }, [hydrateState]);

  useEffect(() => {
    if (connectionState !== 'connected') return;
    const timer = window.setInterval(() => {
      setSessionSeconds((s) => s + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [connectionState]);

  const setNoiseLevel = useCallback((level: NoiseLevel) => {
    setNoiseLevelState(level);
    audioRef.current?.setNoiseLevel(level);
  }, []);

  const triggerBargeInFlash = useCallback(() => {
    if (bargeTimerRef.current) {
      window.clearTimeout(bargeTimerRef.current);
    }
    setBargeInFlash(true);
    bargeTimerRef.current = window.setTimeout(() => {
      setBargeInFlash(false);
    }, 2600);
  }, []);

  const closeActiveBubble = useCallback((role: 'user' | 'model', interrupted = false) => {
    const ref = role === 'user' ? activeUserIdRef : activeModelIdRef;
    const targetId = ref.current;
    if (!targetId) return;
    setBubbles((prev) =>
      prev
        .filter((b) => b.id !== targetId || b.text.trim().length > 0)
        .map((b) =>
          b.id === targetId
            ? { ...b, streaming: false, interrupted: interrupted || b.interrupted }
            : b
        )
    );
    ref.current = null;
  }, []);

  const handleServerJson = useCallback(
    (raw: string) => {
      let msg: Record<string, unknown>;
      try {
        msg = JSON.parse(raw);
      } catch {
        return;
      }

      const type = msg.type as string;
      if (type === 'floor_state' && msg.state) {
        const st = msg.state as FloorState;
        setFloorState(st);
        setLiveMutations(st.audit_mutations ?? []);
      } else if (type === 'session_ready' || type === 'session_recovered') {
        setConnectionState('connected');
        if (msg.provider) setProvider(msg.provider as ProviderInfo);
        if (type === 'session_recovered') {
          audioRef.current?.flushPlayback();
          closeActiveBubble('model', true);
        }
        if (queuedTextRef.current.length > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
          for (const txt of queuedTextRef.current) {
            wsRef.current.send(JSON.stringify({ type: 'text', text: txt }));
          }
          queuedTextRef.current = [];
        }
      } else if (type === 'latency_ms') {
        setFirstAudioMs(Number(msg.first_audio_ms));
      } else if (type === 'tool_rt_ms') {
        setLastToolTiming({
          tool: String(msg.tool),
          tool_rt_ms: Number(msg.tool_rt_ms),
          status: String(msg.status),
        });
      } else if (type === 'barge_in') {
        audioRef.current?.flushPlayback();
        closeActiveBubble('model', true);
        triggerBargeInFlash();
      } else if (type === 'transcript') {
        const role = (msg.role as 'user' | 'model') ?? 'model';
        const chunk = String(msg.text ?? '').replace(/<ctrl\d+>/gi, '');
        const hasVisibleText = chunk.trim().length > 0;
        const finished = Boolean(msg.finished);

        if (role === 'model' && activeUserIdRef.current && hasVisibleText) {
          closeActiveBubble('user');
        }

        const ref = role === 'user' ? activeUserIdRef : activeModelIdRef;
        if (!ref.current) {
          if (!hasVisibleText) return;
          const newId = `${role}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
          ref.current = newId;
          setBubbles((prev) => [
            ...prev,
            {
              id: newId,
              role,
              text: chunk.trimStart(),
              streaming: role === 'model' ? true : !finished,
              timestamp: nowTimeLabel(),
            },
          ]);
          if (role === 'user' && finished) {
            ref.current = null;
          }
        } else {
          const id = ref.current;
          if (hasVisibleText) {
            setBubbles((prev) =>
              prev.map((b) =>
                b.id === id
                  ? {
                      ...b,
                      text: appendChunkText(b.text, chunk),
                      streaming: role === 'model' ? true : !finished,
                    }
                  : b
              )
            );
          }
          if (role === 'user' && finished) {
            closeActiveBubble('user');
          }
        }
      } else if (type === 'turn_complete') {
        audioRef.current?.markTurnComplete();
        closeActiveBubble('user');
        closeActiveBubble('model');
      } else if (type === 'citation') {
        const incoming = (msg.citations as Citation[]) ?? [];
        setCitationQuery(String(msg.query ?? ''));
        setExpandedTerms((msg.expanded_terms as string[]) ?? []);
        setCitations((prev) => {
          const byKey = new Map<string, Citation>();
          for (const c of incoming) {
            byKey.set(`${c.doc_id}:${c.section_ref}`, c);
          }
          for (const c of prev) {
            const key = `${c.doc_id}:${c.section_ref}`;
            if (!byKey.has(key)) byKey.set(key, c);
          }
          return Array.from(byKey.values()).slice(0, 6);
        });
      } else if (type === 'pending_action' && msg.pending_action) {
        const pa = msg.pending_action as PendingAction;
        setFloorState((prev) => {
          const rest = prev.pending_actions.filter((p) => p.action_id !== pa.action_id);
          return { ...prev, pending_actions: [pa, ...rest] };
        });
      } else if (type === 'db_mutation' && msg.mutation) {
        const m = msg.mutation as {
          mutation_id: string;
          timestamp: string;
          tool_name: string;
          table_name: string;
          record_key: string;
          before: Record<string, unknown>;
          after: Record<string, unknown>;
        };
        const formatted: AuditMutationRow = {
          mutation_id: m.mutation_id,
          timestamp: m.timestamp,
          tool_name: m.tool_name,
          table_name: m.table_name,
          record_key: m.record_key,
          before_json: JSON.stringify(m.before),
          after_json: JSON.stringify(m.after),
          trigger_context: '',
        };
        setLiveMutations((prev) => [formatted, ...prev].slice(0, 25));
      } else if (type === 'session_closed') {
        setMicActive(false);
        setConnectionState('disconnected');
        setWaveform(Array(WAVE_BARS).fill(0.06));
        closeActiveBubble('user');
        closeActiveBubble('model');
        void audioRef.current?.stop();
        audioRef.current = null;
      } else if (type === 'error') {
        setErrorMessage(String(msg.message ?? 'Live session error'));
        setConnectionState('error');
      }
    },
    [closeActiveBubble, triggerBargeInFlash]
  );

  const stopSession = useCallback(async () => {
    setMicActive(false);
    setConnectionState('disconnected');
    setWaveform(Array(WAVE_BARS).fill(0.06));
    closeActiveBubble('user');
    closeActiveBubble('model');

    if (wsRef.current) {
      try {
        if (wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: 'audio_stream_end' }));
        }
        wsRef.current.close();
      } catch {
        // Ignore close error
      }
      wsRef.current = null;
    }

    if (audioRef.current) {
      await audioRef.current.stop();
      audioRef.current = null;
    }
  }, [closeActiveBubble]);

  const openSocket = useCallback(
    async (withMic: boolean) => {
      setErrorMessage(null);
      setConnectionState('connecting');
      setSessionSeconds(0);

      const ws = new WebSocket(WS_URL);
      ws.binaryType = 'arraybuffer';
      wsRef.current = ws;

      const engine = new AudioEngine();
      engine.setNoiseLevel(noiseLevel);
      audioRef.current = engine;

      ws.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          engine.enqueuePcm24k(event.data);
        } else if (typeof event.data === 'string') {
          handleServerJson(event.data);
        }
      };

      ws.onerror = () => {
        setErrorMessage('WebSocket connection to /ws/live failed. Ensure FastAPI is running on port 8000.');
        setConnectionState('error');
      };

      ws.onclose = () => {
        setMicActive(false);
        setConnectionState((prev) => (prev === 'error' ? 'error' : 'disconnected'));
      };

      ws.onopen = async () => {
        try {
          if (withMic) {
            await engine.start({
              onMicPcm: (pcmBuffer, rms) => {
                if (ws.readyState === WebSocket.OPEN) {
                  ws.send(pcmBuffer);
                }
                const scaled = Math.min(1, Math.max(0.06, rms * 5.5));
                setWaveform((prev) => [...prev.slice(1), scaled]);
              },
              onSpeechActive: () => {
                if (ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ type: 'speech_active' }));
                }
              },
              onSpeechEnd: () => {
                if (ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ type: 'speech_end' }));
                }
              },
            });
            setMicActive(true);
          } else {
            await engine.startPlaybackOnly();
          }
        } catch (err) {
          const msg = err instanceof Error ? err.message : 'Audio initialization failed.';
          setErrorMessage(msg);
          await stopSession();
          setConnectionState('error');
        }
      };
    },
    [handleServerJson, noiseLevel, stopSession]
  );

  const startSession = useCallback(async () => {
    await openSocket(true);
  }, [openSocket]);

  const sendTextTurn = useCallback(
    (text: string) => {
      const clean = text.trim();
      if (!clean) return;
      setBubbles((prev) => [
        ...prev,
        {
          id: `user-txt-${Date.now()}`,
          role: 'user',
          text: clean,
          streaming: false,
          timestamp: nowTimeLabel(),
        },
      ]);

      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN && connectionState === 'connected') {
        wsRef.current.send(JSON.stringify({ type: 'text', text: clean }));
        return;
      }

      queuedTextRef.current.push(clean);
      if (!wsRef.current || wsRef.current.readyState === WebSocket.CLOSED || wsRef.current.readyState === WebSocket.CLOSING) {
        void openSocket(false);
      }
    },
    [connectionState, openSocket]
  );

  const resetDemo = useCallback(async () => {
    if (isResetting) return;
    setIsResetting(true);
    setResetError(null);
    setErrorMessage(null);

    const maxAttempts = 2;
    let lastError = 'Failed to reset demo DB.';

    try {
      for (let attempt = 1; attempt <= maxAttempts; attempt++) {
        const controller = new AbortController();
        const timeoutId = window.setTimeout(() => controller.abort(), 15000);
        try {
          const res = await fetch(`${API_BASE_URL}/api/reset-demo`, {
            method: 'POST',
            signal: controller.signal,
          });
          if (res.ok) {
            const data = (await res.json()) as FloorState;
            setFloorState(data);
            if (data.provider) setProvider(data.provider);
            setLiveMutations(data.audit_mutations ?? []);
            setCitations([]);
            setCitationQuery('');
            setExpandedTerms([]);
            setBubbles([]);
            setFirstAudioMs(null);
            setLastToolTiming(null);
            setBargeInFlash(false);
            setResetError(null);
            setErrorMessage(null);
            activeUserIdRef.current = null;
            activeModelIdRef.current = null;
            return;
          }

          let detail = `HTTP ${res.status}`;
          try {
            const errJson = (await res.json()) as { detail?: string; message?: string };
            if (errJson.detail || errJson.message) {
              detail = errJson.detail || errJson.message || detail;
            }
          } catch {
            // Response body wasn't JSON (e.g. 502/503 proxy page while Render wakes up)
          }

          const transientWake = res.status === 502 || res.status === 503 || res.status === 504;
          if (transientWake && attempt < maxAttempts) {
            setResetError('Backend waking on Render — retrying...');
            await new Promise((resolve) => window.setTimeout(resolve, 1500));
            continue;
          }
          lastError = transientWake
            ? 'Backend is still waking up on Render — click Reset Demo DB again in a few seconds.'
            : `Failed to reset demo DB (${detail}).`;
          break;
        } catch (err) {
          const isAbort = err instanceof DOMException && err.name === 'AbortError';
          if (attempt < maxAttempts) {
            setResetError('Backend waking on Render — retrying...');
            await new Promise((resolve) => window.setTimeout(resolve, 1500));
            continue;
          }
          lastError = isAbort
            ? 'Backend wake-up timed out on Render — click Reset Demo DB again.'
            : 'Cannot reach backend (may still be waking up on Render).';
        } finally {
          window.clearTimeout(timeoutId);
        }
      }

      setResetError(lastError);
      setErrorMessage(lastError);
    } finally {
      setIsResetting(false);
    }
  }, [isResetting]);

  useEffect(() => {
    return () => {
      void stopSession();
    };
  }, [stopSession]);

  return {
    connectionState,
    micActive,
    errorMessage,
    isResetting,
    resetError,
    provider,
    floorState,
    firstAudioMs,
    lastToolTiming,
    noiseLevel,
    setNoiseLevel,
    bargeInFlash,
    waveform,
    sessionSeconds,
    bubbles,
    citations,
    citationQuery,
    expandedTerms,
    liveMutations,
    startSession,
    stopSession,
    sendTextTurn,
    resetDemo,
  };
}
