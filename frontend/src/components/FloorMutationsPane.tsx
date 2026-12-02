import { ArrowRight, CheckCircle2, Database, Package, ShieldAlert, Wrench } from 'lucide-react';
import type { AuditMutationRow, FloorState } from '../types';

interface FloorMutationsPaneProps {
  floorState: FloorState;
  liveMutations: AuditMutationRow[];
}

function formatDiffLines(mutation: AuditMutationRow): string[] {
  let before: Record<string, unknown> = {};
  let after: Record<string, unknown> = {};
  try {
    before = JSON.parse(mutation.before_json || '{}');
    after = JSON.parse(mutation.after_json || '{}');
  } catch {
    return [];
  }

  if (mutation.table_name === 'spare_parts_inventory') {
    return [
      `available_qty: ${before.available_qty ?? '?'} → ${after.available_qty ?? '?'}`,
      `reserved_qty: ${before.reserved_qty ?? '?'} → ${after.reserved_qty ?? '?'}`,
    ];
  }
  if (mutation.table_name === 'machines') {
    return [`status: ${before.status ?? '?'} → ${after.status ?? '?'}`];
  }
  if (mutation.table_name === 'work_orders') {
    const partNote = after.reserved_part_sku
      ? ` · ${after.reserved_qty}x ${after.reserved_part_sku}`
      : '';
    const lines = [`+${mutation.record_key} ${after.status ?? 'OPEN'} (${after.priority ?? 'CRITICAL'}${partNote})`];
    if (after.cmms_sync_status) {
      const extId = after.cmms_external_id ? `: ${after.cmms_external_id}` : '';
      const lat =
        after.cmms_latency_ms !== undefined && after.cmms_latency_ms !== null
          ? ` (${after.cmms_latency_ms} ms)`
          : '';
      lines.push(`CMMS ${after.cmms_sync_status}${extId}${lat}`);
    }
    return lines;
  }
  return [];
}

export function FloorMutationsPane({ floorState, liveMutations }: FloorMutationsPaneProps) {
  const latestPending = floorState.pending_actions[0];

  return (
    <section className="flex min-h-0 flex-col rounded-xl border border-slate-800/90 bg-[#0B111B] shadow-lg">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-amber-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            2. Floor State &amp; Real-Time DB Mutations
          </h2>
        </div>
        <span className="font-mono text-[11px] text-slate-400">SQLite WAL · Atomic</span>
      </div>

      <div className="hud-scroll flex-1 space-y-3 overflow-y-auto p-3.5">
        {/* 2x2 Machine Status Grid */}
        <div className="grid grid-cols-2 gap-2.5">
          {floorState.machines.map((m) => {
            const isAlarm = m.status === 'ALARM';
            const isMaint = m.status === 'UNDER_MAINTENANCE';
            return (
              <div
                key={m.machine_id}
                className={`rounded-lg border p-2.5 transition ${
                  isAlarm
                    ? 'border-rose-500/70 bg-rose-950/35 shadow-[0_0_15px_rgba(244,63,94,0.18)]'
                    : isMaint
                      ? 'border-amber-500/60 bg-amber-950/25'
                      : 'border-slate-800 bg-slate-900/70'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono text-sm font-bold text-white">{m.machine_id}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                      isAlarm
                        ? 'bg-rose-500 text-white animate-pulse'
                        : isMaint
                          ? 'bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/50'
                          : 'bg-emerald-500/20 text-emerald-300'
                    }`}
                  >
                    {isAlarm && m.active_alarm_code ? `ALARM ${m.active_alarm_code}` : m.status}
                  </span>
                </div>
                <p className="mt-1 truncate text-[11px] text-slate-300">{m.model_name}</p>
                <div className="mt-1.5 flex items-center justify-between text-[11px]">
                  <span className="text-slate-400">{m.bay_location}</span>
                  <span
                    className={`font-mono font-semibold tabular-nums ${
                      isAlarm ? 'text-rose-300' : 'text-slate-300'
                    }`}
                  >
                    ₹{m.downtime_cost_per_hr_inr.toLocaleString('en-IN')}/hr
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Two-Phase Spoken Read-Back Guardrail Banner */}
        {latestPending && (
          <div
            className={`rounded-xl border p-3 transition ${
              latestPending.status === 'AWAITING_SPEECH_CONFIRM'
                ? 'border-amber-400/80 bg-amber-950/45 shadow-[0_0_18px_rgba(245,158,11,0.2)]'
                : latestPending.status === 'COMMITTED'
                  ? 'border-emerald-500/60 bg-emerald-950/30'
                  : 'border-slate-700 bg-slate-900/60'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                {latestPending.status === 'AWAITING_SPEECH_CONFIRM' ? (
                  <ShieldAlert className="h-4 w-4 text-amber-400 animate-pulse" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                )}
                <span className="text-xs font-bold uppercase tracking-wider text-white">
                  Read-Back Guardrail · {latestPending.action_id}
                </span>
              </div>
              <span
                className={`rounded px-2 py-0.5 font-mono text-[10px] font-bold ${
                  latestPending.status === 'AWAITING_SPEECH_CONFIRM'
                    ? 'bg-amber-500 text-slate-950'
                    : latestPending.status === 'COMMITTED'
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : 'bg-slate-700 text-slate-300'
                }`}
              >
                {latestPending.status}
              </span>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-200">
              {latestPending.readback_summary_en}
            </p>
          </div>
        )}

        {/* Real-Time DB Mutation Diff Stream */}
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              <Wrench className="h-3.5 w-3.5 text-emerald-400" />
              <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
                Real-Time SQLite Mutation Diffs
              </h3>
            </div>
            <span className="font-mono text-[10px] text-slate-500">
              {liveMutations.length} committed
            </span>
          </div>

          {liveMutations.length === 0 ? (
            <p className="rounded border border-dashed border-slate-800 px-3 py-2 text-xs text-slate-500">
              No DB writes yet — Phase 1 read-back confirmation required before any SQLite mutation commits.
            </p>
          ) : (
            <div className="space-y-2">
              {liveMutations.slice(0, 6).map((mut) => {
                const diffs = formatDiffLines(mut);
                return (
                  <div
                    key={mut.mutation_id}
                    className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 px-2.5 py-2"
                  >
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-mono font-bold text-emerald-300">
                        {mut.table_name} · {mut.record_key}
                      </span>
                      <span className="font-mono text-[10px] text-slate-400">
                        {mut.mutation_id}
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {diffs.map((line) => (
                        <span
                          key={line}
                          className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-emerald-200"
                        >
                          <ArrowRight className="h-3 w-3 text-emerald-400" />
                          {line}
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Live Work Orders & CMMS Sync Strip */}
        {floorState.work_orders.length > 0 && (
          <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
                Work Orders · CMMS Mirror
              </span>
              <span className="font-mono text-[10px] text-slate-500">
                {floorState.provider?.cmms_mode === 'live' ? 'LIVE REST' : 'SANDBOX REST'}
              </span>
            </div>
            <div className="space-y-1.5">
              {floorState.work_orders.slice(0, 3).map((wo) => {
                const syncStatus = wo.cmms_sync_status ?? 'SYNCED';
                const syncStyle =
                  syncStatus === 'SYNCED'
                    ? 'border-emerald-500/40 bg-emerald-950/40 text-emerald-300'
                    : syncStatus === 'QUEUED_RETRY'
                      ? 'border-amber-500/40 bg-amber-950/40 text-amber-300'
                      : 'border-slate-700 bg-slate-900 text-slate-300';
                return (
                  <div
                    key={wo.wo_id}
                    className="flex items-center justify-between gap-2 rounded bg-slate-950/70 px-2.5 py-1.5 text-xs"
                  >
                    <div className="min-w-0 truncate">
                      <span className="font-mono font-semibold text-slate-100">{wo.wo_id}</span>
                      <span className="ml-2 text-[11px] text-slate-400">
                        {wo.machine_id} · {wo.priority}
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5 font-mono text-[10px]">
                      {wo.cmms_external_id && (
                        <span className="text-indigo-300">{wo.cmms_external_id}</span>
                      )}
                      <span className={`rounded border px-1.5 py-0.5 font-bold ${syncStyle}`}>
                        {syncStatus}
                        {wo.cmms_latency_ms != null ? ` · ${wo.cmms_latency_ms}ms` : ''}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Live Spare-Parts Quick Strip */}
        <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
          <div className="mb-2 flex items-center gap-1.5">
            <Package className="h-3.5 w-3.5 text-cyan-400" />
            <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
              Store Spare-Parts Inventory
            </h3>
          </div>
          <div className="space-y-1.5">
            {floorState.spare_parts.slice(0, 4).map((p) => (
              <div
                key={p.part_sku}
                className="flex items-center justify-between rounded bg-slate-950/70 px-2.5 py-1.5 text-xs"
              >
                <div className="min-w-0 pr-2">
                  <span className="font-mono font-semibold text-slate-100">{p.part_sku}</span>
                  <span className="ml-2 text-[11px] text-slate-400">{p.bin_location}</span>
                </div>
                <div className="flex shrink-0 items-center gap-2 font-mono text-[11px] tabular-nums">
                  <span className="text-emerald-300">Avail: {p.available_qty}</span>
                  {p.reserved_qty > 0 && (
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-amber-300">
                      Rsv: {p.reserved_qty}
                    </span>
                  )}
                  <span className="text-slate-400">₹{p.unit_cost_inr.toLocaleString('en-IN')}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
