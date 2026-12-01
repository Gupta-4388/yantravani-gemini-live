import { FormEvent, useEffect, useRef, useState } from 'react';
import { AlertTriangle, Mic, MicOff, Radio, Send } from 'lucide-react';
import type { ConnectionState } from '../hooks/useYantraVani';
import type { TranscriptBubble } from '../types';

interface VoiceTranscriptPaneProps {
  connectionState: ConnectionState;
  micActive: boolean;
  errorMessage: string | null;
  bargeInFlash: boolean;
  waveform: number[];
  bubbles: TranscriptBubble[];
  onStart: () => void;
  onStop: () => void;
  onSendText: (text: string) => void;
}

const SAMPLE_PROMPTS = [
  'VMC-04 pe Alarm 4012 aa raha hai, manual check karke batao',
  'Rukko, coolant green hai—motor chala vedi avuthundi aur bearing sound vasthundi!',
  'Haan confirm karo, Work Order bana do aur 2 bearings reserve karo',
];

export function VoiceTranscriptPane({
  connectionState,
  micActive,
  errorMessage,
  bargeInFlash,
  waveform,
  bubbles,
  onStart,
  onStop,
  onSendText,
}: VoiceTranscriptPaneProps) {
  const [draft, setDraft] = useState('');
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [bubbles]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) return;
    onSendText(draft);
    setDraft('');
  };

  const isLive = connectionState === 'connected' || connectionState === 'connecting';

  return (
    <section className="flex min-h-0 flex-col rounded-xl border border-slate-800/90 bg-[#0B111B] shadow-lg">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <Radio className="h-4 w-4 text-cyan-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            1. Live Voice &amp; Bilingual Transcript
          </h2>
        </div>

        {bargeInFlash ? (
          <span className="flex items-center gap-1 rounded-full bg-rose-500/20 px-2.5 py-0.5 font-mono text-[11px] font-bold text-rose-300 ring-1 ring-rose-500/60 animate-pulse">
            <AlertTriangle className="h-3 w-3" />
            BARGE-IN DETECTED
          </span>
        ) : (
          <span className="font-mono text-[11px] text-slate-400">
            16kHz PCM In · 24kHz Out
          </span>
        )}
      </div>

      {/* Mic Hero & Waveform */}
      <div className="border-b border-slate-800/80 bg-slate-950/60 px-4 py-3">
        <div className="flex items-center gap-3">
          {!isLive ? (
            <button
              type="button"
              onClick={onStart}
              className="flex shrink-0 items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2.5 text-sm font-bold text-slate-950 shadow-md transition hover:bg-emerald-400"
            >
              <Mic className="h-4 w-4" />
              Start Live Mic
            </button>
          ) : (
            <button
              type="button"
              onClick={onStop}
              className="flex shrink-0 items-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-bold text-white shadow-md transition hover:bg-rose-500"
            >
              <MicOff className="h-4 w-4" />
              {micActive ? 'Stop Mic' : 'End Session'}
            </button>
          )}

          <div
            className="flex h-11 flex-1 items-center gap-1 rounded-lg border border-slate-800 bg-slate-900/90 px-3"
            aria-label="Live microphone waveform"
          >
            {waveform.map((val, idx) => (
              <div
                key={idx}
                className={`flex-1 rounded-full transition-all duration-75 ${
                  bargeInFlash
                    ? 'bg-rose-400'
                    : micActive
                      ? 'bg-cyan-400'
                      : 'bg-slate-700'
                }`}
                style={{ height: `${Math.round(val * 32)}px` }}
              />
            ))}
          </div>
        </div>

        {errorMessage && (
          <p className="mt-2 rounded-md border border-rose-500/40 bg-rose-950/50 px-2.5 py-1.5 text-xs text-rose-200">
            {errorMessage}
          </p>
        )}
      </div>

      {/* Transcript Stream */}
      <div ref={scrollRef} className="hud-scroll flex-1 space-y-2.5 overflow-y-auto p-3.5">
        {bubbles.length === 0 ? (
          <div className="flex h-full flex-col justify-center rounded-lg border border-dashed border-slate-800 bg-slate-950/40 p-4 text-center">
            <p className="text-sm font-medium text-slate-300">
              Speak in Hinglish, Tenglish, or English
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Try asking about <span className="font-mono text-rose-300">VMC-04 Alarm 4012</span>, then interrupt Vikram mid-sentence when you check the coolant gauge.
            </p>
            <div className="mt-3 space-y-1.5 text-left">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => onSendText(sample)}
                  className="block w-full rounded-md border border-slate-800 bg-slate-900/80 px-2.5 py-1.5 text-left text-[11px] text-slate-300 transition hover:border-cyan-500/40 hover:text-cyan-200"
                >
                  “{sample}”
                </button>
              ))}
            </div>
          </div>
        ) : (
          bubbles.map((b) => (
            <div
              key={b.id}
              className={`flex flex-col ${b.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                <span>{b.role === 'user' ? 'Fitter (Native Audio · Auto-Caption)' : 'Vikram (YantraVani)'}</span>
                <span className="font-mono text-slate-500">{b.timestamp}</span>
                {b.streaming && (
                  <span className="rounded bg-cyan-500/20 px-1.5 py-0.2 text-cyan-300">
                    SPEAKING
                  </span>
                )}
                {b.interrupted && (
                  <span className="rounded bg-rose-500/20 px-1.5 py-0.2 text-rose-300">
                    INTERRUPTED
                  </span>
                )}
              </div>
              <div
                className={`max-w-[92%] rounded-xl px-3 py-2 text-sm leading-relaxed ${
                  b.role === 'user'
                    ? 'border border-amber-500/30 bg-amber-950/35 text-amber-50'
                    : b.interrupted
                      ? 'border border-rose-500/40 bg-rose-950/25 text-slate-200'
                      : 'border border-cyan-500/30 bg-slate-900 text-slate-100'
                }`}
              >
                {b.text}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Typed Fallback (Always Enabled — Auto-Connects /ws/live if Offline) */}
      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-slate-800 bg-slate-950/70 px-3 py-2.5"
      >
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={
            connectionState === 'connected'
              ? 'Send text turn in Hinglish / Tenglish...'
              : 'Type Hinglish / Tenglish turn (auto-connects session)...'
          }
          className="flex-1 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!draft.trim()}
          className="flex items-center gap-1 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-cyan-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-400 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          Send
        </button>
      </form>
    </section>
  );
}
