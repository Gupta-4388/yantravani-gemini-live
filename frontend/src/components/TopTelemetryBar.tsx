import { Activity, Cpu, RotateCcw, Volume2, Zap } from 'lucide-react';
import type { NoiseLevel } from '../audio/AudioEngine';
import type { ConnectionState } from '../hooks/useYantraVani';
import type { ProviderInfo, ToolTiming } from '../types';

interface TopTelemetryBarProps {
  connectionState: ConnectionState;
  provider: ProviderInfo | null;
  firstAudioMs: number | null;
  lastToolTiming: ToolTiming | null;
  noiseLevel: NoiseLevel;
  onNoiseLevelChange: (level: NoiseLevel) => void;
  onResetDemo: () => void;
  isResetting?: boolean;
  resetError?: string | null;
}

const NOISE_OPTIONS: { value: NoiseLevel; label: string }[] = [
  { value: 'OFF', label: 'OFF' },
  { value: '75dB', label: '75 dB' },
  { value: '85dB', label: '85 dB' },
];

export function TopTelemetryBar({
  connectionState,
  provider,
  firstAudioMs,
  lastToolTiming,
  noiseLevel,
  onNoiseLevelChange,
  onResetDemo,
  isResetting = false,
  resetError = null,
}: TopTelemetryBarProps) {
  const statusMeta = {
    connected: { dot: 'bg-emerald-400 animate-pulse', text: 'LIVE AUDIO', color: 'text-emerald-300' },
    connecting: { dot: 'bg-amber-400 animate-ping', text: 'CONNECTING', color: 'text-amber-300' },
    error: { dot: 'bg-rose-500', text: 'LINK ERROR', color: 'text-rose-300' },
    disconnected: { dot: 'bg-slate-500', text: 'STANDBY', color: 'text-slate-400' },
  }[connectionState];

  const modelLabel = provider?.model?.includes('3.8')
    ? 'Gemini 3.8 Live'
    : 'Gemini Live 2.5';

  const latencyColor =
    firstAudioMs === null
      ? 'text-slate-400 border-slate-800 bg-slate-900/80'
      : firstAudioMs <= 800
        ? 'text-emerald-300 border-emerald-500/40 bg-emerald-950/50'
        : 'text-amber-300 border-amber-500/40 bg-amber-950/50';

  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/90 bg-[#0B111B] px-4 py-2.5 shadow-md">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/30">
            <Cpu className="h-4 w-4" />
          </span>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-tight text-white">YantraVani</h1>
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                PS1 · Shop-Floor HUD
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Peenya MSME CNC Bay · Hinglish / Tenglish ↔ English OEM Decision Agent
            </p>
          </div>
        </div>

        <div className="ml-2 flex items-center gap-2 rounded-full border border-slate-800 bg-slate-950/80 px-3 py-1">
          <span className={`h-2.5 w-2.5 rounded-full ${statusMeta.dot}`} />
          <span className={`font-mono text-xs font-semibold ${statusMeta.color}`}>
            {statusMeta.text}
          </span>
        </div>

        <div className="hidden items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-950/40 px-3 py-1 xl:flex">
          <Zap className="h-3.5 w-3.5 text-cyan-400" />
          <span className="font-mono text-xs font-medium text-cyan-200">{modelLabel}</span>
          <span className="text-[10px] text-cyan-400/80">
            ({provider?.voice ?? 'Orus'} · {provider?.language_code ?? 'en-IN'})
          </span>
        </div>

        <div
          className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 md:flex ${
            provider?.cmms_mode === 'live'
              ? 'border-emerald-500/40 bg-emerald-950/40 text-emerald-300'
              : 'border-indigo-500/30 bg-indigo-950/40 text-indigo-200'
          }`}
          title={provider?.cmms_endpoint ?? '/api/cmms-sandbox/v1'}
        >
          <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            CMMS
          </span>
          <span className="font-mono text-[11px] font-bold uppercase">
            {provider?.cmms_mode === 'live' ? 'LIVE' : 'SANDBOX'}
          </span>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <div className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 ${latencyColor}`}>
          <Activity className="h-3.5 w-3.5" />
          <span className="text-[11px] uppercase tracking-wide text-slate-400">First-Audio</span>
          <span className="font-mono text-xs font-bold tabular-nums">
            {firstAudioMs !== null ? `${firstAudioMs} ms` : '— ms'}
          </span>
        </div>

        <div className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900/80 px-2.5 py-1 text-sky-300">
          <span className="text-[11px] uppercase tracking-wide text-slate-400">Tool RT</span>
          <span className="font-mono text-xs font-bold tabular-nums">
            {lastToolTiming ? `${lastToolTiming.tool_rt_ms} ms` : '— ms'}
          </span>
          {lastToolTiming && (
            <span className="hidden font-mono text-[10px] text-slate-400 md:inline">
              ({lastToolTiming.tool})
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 px-2 py-1">
          <Volume2 className="h-3.5 w-3.5 text-amber-400" />
          <span className="text-[11px] font-medium text-slate-400">CNC Noise</span>
          <div className="flex rounded-md bg-slate-900 p-0.5">
            {NOISE_OPTIONS.map((opt) => {
              const active = noiseLevel === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => onNoiseLevelChange(opt.value)}
                  className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold transition ${
                    active
                      ? opt.value === 'OFF'
                        ? 'bg-slate-700 text-white'
                        : 'bg-amber-500 text-slate-950'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        {resetError && (
          <span
            className="max-w-xs truncate rounded-md border border-amber-500/40 bg-amber-950/50 px-2.5 py-1 text-[11px] font-medium text-amber-200"
            title={resetError}
          >
            {resetError}
          </span>
        )}

        <button
          type="button"
          onClick={onResetDemo}
          disabled={isResetting}
          className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-semibold text-slate-200 transition hover:border-amber-500/50 hover:bg-slate-800 hover:text-amber-300 disabled:cursor-wait disabled:opacity-60"
        >
          <RotateCcw className={`h-3.5 w-3.5 ${isResetting ? 'animate-spin text-amber-300' : ''}`} />
          {isResetting ? 'Resetting...' : 'Reset Demo DB'}
        </button>
      </div>
    </header>
  );
}
