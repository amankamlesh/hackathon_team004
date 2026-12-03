import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileCode2,
  GitCompare,
  Info,
  ListChecks,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import type { PrecedentCard as PrecedentCardType } from '../types';
import { CategoryBadge, ConfidenceBadge, SeverityBadge, VerificationBadge } from './Badge';

interface PrecedentCardProps {
  card: PrecedentCardType;
  isLookup: boolean;
  checkedSteps: string[];
  onToggleStep: (recordId: string, step: string) => void;
  onInspectId: (recordId: string) => void;
  onSelectForFeedback: (recordId: string) => void;
}

const SCORE_METRICS: Array<{ key: string; label: string; max: number; color: string }> = [
  { key: 'version', label: 'Version', max: 30, color: 'bg-sky-500' },
  { key: 'component', label: 'Component', max: 20, color: 'bg-indigo-500' },
  { key: 'keywords', label: 'Keywords', max: 25, color: 'bg-teal-500' },
  { key: 'recency', label: 'Recency', max: 10, color: 'bg-amber-500' },
  { key: 'resolution', label: 'Verification', max: 15, color: 'bg-emerald-500' },
];

export function PrecedentCard({
  card,
  isLookup,
  checkedSteps,
  onToggleStep,
  onInspectId,
  onSelectForFeedback,
}: PrecedentCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [activeTab, setActiveTab] = useState<'claims' | 'diff' | 'json'>('claims');

  const rec = card.source_record || {};
  const isAlert = Boolean(card.concurrent_match) || card.category_label === 'Active Case';

  const coreFields = new Set(['title', 'summary', 'symptoms', 'root_cause']);
  const linkFields = new Set(['affected_cases', 'applicable_cases', 'linked_bugs', 'linked_playbooks', 'related_cases']);
  const coreClaims = (card.claims || []).filter((c) => coreFields.has(c.field));
  const otherClaims = (card.claims || []).filter((c) => !coreFields.has(c.field) && !linkFields.has(c.field));
  const linkClaims = (card.claims || []).filter((c) => linkFields.has(c.field));

  return (
    <div
      className={`rounded-xl border bg-white dark:bg-slate-900 shadow-sm transition-all ${
        isAlert
          ? 'border-amber-300 dark:border-amber-800 border-l-4 border-l-amber-500'
          : card.exact_id_match
          ? 'border-brand-300 dark:border-sky-800 border-l-4 border-l-brand-600'
          : 'border-slate-200 dark:border-slate-800 border-l-4 border-l-teal-600'
      }`}
    >
      {/* Header */}
      <div className="p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => onInspectId(card.record_id)}
                className="font-mono text-base font-extrabold text-brand-700 dark:text-sky-300 hover:underline inline-flex items-center gap-1"
              >
                <span>{card.record_id}</span>
                <ExternalLink className="w-3.5 h-3.5 opacity-60" />
              </button>
              <CategoryBadge category={card.category_label} />
              <SeverityBadge severity={rec.severity as string | undefined} />
              <VerificationBadge status={card.verification_status} diagnosticOnly={card.diagnostic_only} />
              {card.exact_id_match && (
                <span className="rounded-md bg-brand-600 text-white px-2 py-0.5 text-[11px] font-bold">
                  Exact ID Match
                </span>
              )}
              {card.linked_id_match && !card.exact_id_match && (
                <span className="rounded-md bg-indigo-600 text-white px-2 py-0.5 text-[11px] font-bold">
                  Linked Record
                </span>
              )}
              {card.concurrent_match && (
                <span className="rounded-md bg-amber-500 text-white px-2 py-0.5 text-[11px] font-bold">
                  Concurrent Peer
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
              <span className="font-semibold text-slate-700 dark:text-slate-200">{card.match_label}</span>
              <span>· Version: <strong className="font-mono text-slate-700 dark:text-slate-200">{card.product_version || 'unknown'}</strong></span>
              <span>· Component: <strong className="font-mono text-slate-700 dark:text-slate-200">{card.component || 'unknown'}</strong></span>
              {Boolean(rec.owner) && <span>· Owner: {String(rec.owner)}</span>}
              {Boolean(rec.customer) && <span>· Customer: {String(rec.customer)}</span>}
              {card.created_date && <span>· Date: {card.created_date}</span>}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {card.learned_relevance !== undefined && card.learned_relevance !== null && (
              <span
                title="Locally learned relevance estimate (not a fix-success probability)"
                className="inline-flex items-center gap-1 rounded-full border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-950/60 px-2.5 py-0.5 text-xs font-bold text-indigo-700 dark:text-indigo-300"
              >
                <Sparkles className="w-3 h-3" />
                {Math.round(card.learned_relevance * 100)}% ML
              </span>
            )}
            <ConfidenceBadge confidence={card.confidence} />
          </div>
        </div>

        {/* Score Breakdown Mini-Bars */}
        <div className="mt-3.5 grid grid-cols-5 gap-2">
          {SCORE_METRICS.map((m) => {
            const val = Number(card.score_breakdown?.[m.key] ?? 0);
            const pct = Math.min(100, Math.round((val / m.max) * 100));
            return (
              <div key={m.key} className="space-y-1">
                <div className="flex justify-between text-[10px] text-slate-500 dark:text-slate-400">
                  <span>{m.label}</span>
                  <span className="font-mono font-semibold">{val}</span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div className={`h-full rounded-full ${m.color}`} style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>

        {/* Core Grounded Claims */}
        {coreClaims.length > 0 && (
          <div className="mt-4 space-y-1.5 text-sm">
            {coreClaims.map((claim, idx) => (
              <div key={idx} className="rounded-lg bg-slate-50 dark:bg-slate-800/50 px-3 py-2 border border-slate-100 dark:border-slate-800">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mr-2">
                  {claim.field.replace(/_/g, ' ')}:
                </span>
                <span className="text-slate-800 dark:text-slate-200">{claim.text}</span>
                <span className="ml-1.5 font-mono text-[11px] text-slate-400">[{claim.record_id}]</span>
              </div>
            ))}
          </div>
        )}

        {/* Why Matched */}
        <div className="mt-3 flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300 bg-sky-50/60 dark:bg-sky-950/20 border border-sky-100 dark:border-sky-900/50 rounded-lg p-2.5">
          <Info className="w-4 h-4 text-sky-600 dark:text-sky-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-slate-800 dark:text-slate-100">Why matched: </span>
            {card.why_matched}
          </div>
        </div>

        {/* Guardrail Differences */}
        {card.key_differences && card.key_differences.length > 0 && (
          <div className="mt-2.5 space-y-1">
            {card.key_differences.map((diff, i) => {
              const severe = diff.includes('VERSION MISMATCH') || diff.includes('SYMPTOM CONTRADICTION') || diff.includes('UNVERIFIED');
              return (
                <div
                  key={i}
                  className={`flex items-start gap-2 rounded-lg px-2.5 py-1.5 text-xs ${
                    severe
                      ? 'bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-900 dark:text-amber-200'
                      : 'bg-slate-50 dark:bg-slate-800/40 text-slate-600 dark:text-slate-400'
                  }`}
                >
                  {severe ? <ShieldAlert className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-600" /> : <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 opacity-60" />}
                  <span>{diff}</span>
                </div>
              );
            })}
          </div>
        )}

        {/* Grounded Next Steps */}
        <div className="mt-4">
          <div className="flex items-center justify-between mb-1.5">
            <h4 className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              <ListChecks className="w-3.5 h-3.5 text-teal-600" />
              <span>{isLookup ? 'Documented Actions' : 'Source Actions — Verify Applicability Before Use'}</span>
            </h4>
            {card.diagnostic_only && (
              <span className="text-[11px] font-medium text-amber-700 dark:text-amber-400">
                Diagnostic collection only
              </span>
            )}
          </div>

          {card.next_steps && card.next_steps.length > 0 ? (
            <ul className="space-y-1.5">
              {card.next_steps.map((step, i) => {
                const isChecked = checkedSteps.includes(step);
                return (
                  <li key={i}>
                    <label
                      className={`flex items-start gap-2.5 rounded-lg border px-3 py-2 text-xs cursor-pointer transition ${
                        isChecked
                          ? 'border-emerald-300 bg-emerald-50/70 dark:border-emerald-800 dark:bg-emerald-950/30'
                          : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => onToggleStep(card.record_id, step)}
                        className="mt-0.5 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                      />
                      <span className={isChecked ? 'line-through text-slate-500' : 'text-slate-800 dark:text-slate-200'}>
                        {step}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          ) : (
            <div className="rounded-lg border border-dashed border-slate-300 dark:border-slate-700 px-3 py-2 text-xs text-slate-500">
              No action steps documented in source record (grounding rule: steps are never invented).
            </div>
          )}
        </div>

        {/* Linked Records Pills */}
        {linkClaims.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-semibold uppercase text-slate-400 mr-1">Linked:</span>
            {linkClaims.map((lc, i) => (
              <button
                key={`${lc.field}-${lc.text}-${i}`}
                type="button"
                onClick={() => onInspectId(lc.text)}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-0.5 font-mono text-[11px] font-semibold text-brand-700 dark:text-sky-300 hover:border-brand-400"
                title={`${lc.field}: ${lc.text}`}
              >
                <span>{lc.text}</span>
              </button>
            ))}
          </div>
        )}

        {/* Card Footer Actions */}
        <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:text-brand-600"
          >
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            <span>{expanded ? 'Hide details, diff & raw JSON' : 'Inspect claims, ticket diff & raw JSON'}</span>
          </button>

          <button
            type="button"
            onClick={() => onSelectForFeedback(card.record_id)}
            className="inline-flex items-center gap-1 rounded-md bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:text-slate-200"
          >
            <CheckCircle2 className="w-3.5 h-3.5 text-teal-600" />
            <span>Review / Log Fix</span>
          </button>
        </div>
      </div>

      {/* Expanded Inspector */}
      {expanded && (
        <div className="border-t border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/40 p-4 sm:p-5 space-y-3 rounded-b-xl">
          <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
            {[
              { id: 'claims', label: 'All Source Claims', icon: Info },
              { id: 'diff', label: 'Ticket vs Record Diff', icon: GitCompare },
              { id: 'json', label: 'Raw Source JSON', icon: FileCode2 },
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id as 'claims' | 'diff' | 'json')}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    activeTab === tab.id
                      ? 'bg-brand-600 text-white'
                      : 'text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          {activeTab === 'claims' && (
            <div className="space-y-1.5 text-xs">
              {otherClaims.length > 0 ? (
                otherClaims.map((c, idx) => (
                  <div key={idx} className="flex flex-wrap gap-2 py-1 border-b border-slate-200/60 dark:border-slate-800/60 last:border-0">
                    <span className="font-semibold uppercase text-slate-500 min-w-[130px]">{c.field.replace(/_/g, ' ')}</span>
                    <span className="flex-1 text-slate-800 dark:text-slate-200">{c.text}</span>
                    <span className="font-mono text-slate-400">[{c.record_id}]</span>
                  </div>
                ))
              ) : (
                <p className="text-slate-500">No additional metadata claims.</p>
              )}
              <p className="pt-1 text-[11px] text-slate-500">
                All displayed claims are deterministically verified against the source record payload.
              </p>
            </div>
          )}

          {activeTab === 'diff' && (
            <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 uppercase">
                  <tr>
                    <th className="px-3 py-2 font-semibold">Field</th>
                    <th className="px-3 py-2 font-semibold">Incoming Ticket</th>
                    <th className="px-3 py-2 font-semibold">Source Record</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900">
                  {(card.comparison || []).map((row) => {
                    const tVal = typeof row.ticket === 'object' ? JSON.stringify(row.ticket) : String(row.ticket);
                    const rVal = typeof row.record === 'object' ? JSON.stringify(row.record) : String(row.record);
                    const differs = tVal !== 'Not specified' && rVal !== 'Not specified' && tVal.toLowerCase() !== rVal.toLowerCase();
                    return (
                      <tr key={row.field} className={differs ? 'bg-amber-50/40 dark:bg-amber-950/20' : ''}>
                        <td className="px-3 py-2 font-mono font-semibold text-slate-600 dark:text-slate-300">{row.field}</td>
                        <td className="px-3 py-2">{tVal}</td>
                        <td className="px-3 py-2">{rVal}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === 'json' && (
            <pre className="rounded-lg bg-slate-900 text-slate-100 p-3 font-mono text-xs overflow-x-auto max-h-64">
              {JSON.stringify(rec, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
