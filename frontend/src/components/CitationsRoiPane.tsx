import { BookOpen, IndianRupee, ShieldCheck, TrendingUp } from 'lucide-react';
import type { Citation, FloorState } from '../types';

interface CitationsRoiPaneProps {
  citations: Citation[];
  citationQuery: string;
  expandedTerms: string[];
  sessionSeconds: number;
  floorState: FloorState;
}

export function CitationsRoiPane({
  citations,
  citationQuery,
  expandedTerms,
  sessionSeconds,
  floorState,
}: CitationsRoiPaneProps) {
  const activeAlarmMachine = floorState.machines.find((m) => m.machine_id === 'VMC-04');
  const downtimePerHr = activeAlarmMachine?.downtime_cost_per_hr_inr ?? 18000;
  const bearing = floorState.spare_parts.find((p) => p.part_sku === 'SKF-6205-2RS');
  const partSavings = bearing
    ? bearing.emergency_markup_cost_inr - bearing.unit_cost_inr
    : 11700;

  // Base Gemini Live API rate (~₹1.95/min; min displayed baseline ₹1.95 for active triage)
  const estApiCostInr = Math.max(1.95, Number(((sessionSeconds / 60) * 1.95).toFixed(2)));
  const committedWos = floorState.work_orders.filter((w) => w.status === 'OPEN').length;

  return (
    <section className="flex min-h-0 flex-col rounded-xl border border-slate-800/90 bg-[#0B111B] shadow-lg">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-cyan-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            3. Cited Enterprise Sources &amp; ROI
          </h2>
        </div>
        <span className="font-mono text-[11px] text-slate-400">FTS5 · Zero Hallucination</span>
      </div>

      <div className="hud-scroll flex-1 space-y-3 overflow-y-auto p-3.5">
        {/* Cross-Lingual Query Expansion Chips */}
        {(citationQuery || expandedTerms.length > 0) && (
          <div className="rounded-lg border border-cyan-500/30 bg-cyan-950/25 p-2.5">
            {citationQuery && (
              <p className="text-[11px] text-cyan-200">
                <span className="font-semibold uppercase text-cyan-400">Query: </span>
                {citationQuery}
              </p>
            )}
            {expandedTerms.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1">
                <span className="text-[10px] font-semibold uppercase text-slate-400">
                  Alias Bridge:
                </span>
                {expandedTerms.slice(0, 6).map((term) => (
                  <span
                    key={term}
                    className="rounded bg-slate-900 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300"
                  >
                    {term}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Pinned OEM / LOTO Citations */}
        <div className="space-y-2.5">
          {citations.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-800 bg-slate-950/40 p-4 text-center">
              <p className="text-xs font-medium text-slate-400">
                English OEM manuals &amp; LOTO SOPs retrieved via Hinglish/Tenglish speech will pin here with exact page &amp; section citations.
              </p>
            </div>
          ) : (
            citations.map((c) => (
              <article
                key={`${c.doc_id}-${c.section_ref}`}
                className={`rounded-lg border p-3 ${
                  c.safety_critical
                    ? 'border-amber-500/50 bg-amber-950/20'
                    : 'border-slate-800 bg-slate-900/75'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-cyan-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-cyan-200">
                      {c.doc_id}
                    </span>
                    <span className="font-mono text-[11px] text-slate-300">
                      {c.page_ref} · {c.section_ref}
                    </span>
                  </div>
                  {c.safety_critical && (
                    <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-300">
                      <ShieldCheck className="h-3 w-3" />
                      Safety Critical
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs font-semibold text-white">{c.doc_title}</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-300">{c.snippet}</p>
              </article>
            ))
          )}
        </div>

        {/* Session Unit Economics & ROI Card */}
        <div className="rounded-xl border border-emerald-500/35 bg-gradient-to-br from-emerald-950/35 to-slate-900/90 p-3.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              <TrendingUp className="h-4 w-4 text-emerald-400" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-300">
                Live Session Unit Economics
              </h3>
            </div>
            <span className="font-mono text-[11px] text-slate-400 tabular-nums">
              {Math.floor(sessionSeconds / 60)}m {String(sessionSeconds % 60).padStart(2, '0')}s
            </span>
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2.5">
            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
              <p className="text-[10px] font-semibold uppercase text-slate-400">
                Gemini Live API Cost
              </p>
              <p className="mt-0.5 flex items-center font-mono text-base font-bold text-cyan-300 tabular-nums">
                <IndianRupee className="h-3.5 w-3.5" />
                {estApiCostInr.toFixed(2)}
                <span className="ml-1 text-[10px] font-normal text-slate-400">/ triage</span>
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
              <p className="text-[10px] font-semibold uppercase text-slate-400">
                Line Downtime Averted
              </p>
              <p className="mt-0.5 flex items-center font-mono text-base font-bold text-emerald-300 tabular-nums">
                <IndianRupee className="h-3.5 w-3.5" />
                {downtimePerHr.toLocaleString('en-IN')}
                <span className="ml-1 text-[10px] font-normal text-slate-400">/ hr</span>
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
              <p className="text-[10px] font-semibold uppercase text-slate-400">
                Emergency Markup Saved
              </p>
              <p className="mt-0.5 flex items-center font-mono text-sm font-bold text-amber-300 tabular-nums">
                <IndianRupee className="h-3.5 w-3.5" />
                {partSavings.toLocaleString('en-IN')}
                <span className="ml-1 text-[10px] font-normal text-slate-400">vs spot buy</span>
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
              <p className="text-[10px] font-semibold uppercase text-slate-400">
                OEM Call-Out Avoided
              </p>
              <p className="mt-0.5 font-mono text-sm font-bold text-slate-100 tabular-nums">
                ₹5k–₹15k
                <span className="ml-1 text-[10px] font-normal text-emerald-300">
                  ({committedWos} WO open)
                </span>
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
