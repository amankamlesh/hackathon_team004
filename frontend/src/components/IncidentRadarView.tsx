import React, { useState } from 'react';
import { Clock, GitMerge, Radar, RefreshCw, AlertCircle, CheckCircle2, ExternalLink } from 'lucide-react';
import type { InsightsOverview } from '../types';
import { api } from '../api';
import { SeverityBadge } from './Badge';

interface IncidentRadarViewProps {
  token: string;
  overview: InsightsOverview | null;
  loading: boolean;
  onRefresh: () => void;
  onInspectId: (recordId: string) => void;
  initialCaseId?: string;
}

export function IncidentRadarView({
  token,
  overview,
  loading,
  onRefresh,
  onInspectId,
  initialCaseId,
}: IncidentRadarViewProps) {
  const [caseA, setCaseA] = useState(initialCaseId || '');
  const [caseB, setCaseB] = useState('');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [linkError, setLinkError] = useState<string | null>(null);
  const [linkSuccess, setLinkSuccess] = useState(false);

  const openCases = overview?.active_cases || [];
  const clusters = overview?.incident_clusters || [];
  const slas = overview?.sla || [];
  const dupes = overview?.duplicate_links || [];

  const handleLink = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setLinkError(null);
    setLinkSuccess(false);
    try {
      await api.linkDuplicates(token, { case_id: caseA, peer_id: caseB, note });
      setLinkSuccess(true);
      setNote('');
      onRefresh();
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Failed to link cases');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold tracking-tight flex items-center gap-2">
            <Radar className="w-5 h-5 text-amber-500" />
            <span>Active Incident Radar &amp; Peer Clustering</span>
          </h2>
          <p className="text-xs text-slate-500">
            Live open cases, auto-detected symptom clusters, SLA countdowns, and duplicate linking.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Radar</span>
        </button>
      </div>

      {/* Summary KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-[11px] font-bold uppercase text-slate-500">Active Cases</div>
          <div className="text-2xl font-extrabold mt-1">{openCases.length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-[11px] font-bold uppercase text-slate-500">Active Bugs</div>
          <div className="text-2xl font-extrabold mt-1">{overview?.active_bugs?.length ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-[11px] font-bold uppercase text-slate-500">Symptom Clusters</div>
          <div className="text-2xl font-extrabold mt-1 text-amber-600">{clusters.length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-[11px] font-bold uppercase text-slate-500">Duplicate Links</div>
          <div className="text-2xl font-extrabold mt-1 text-brand-600 dark:text-sky-400">{dupes.length}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Clusters + Open Cases */}
        <div className="lg:col-span-7 space-y-5">
          {/* Incident Clusters */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Auto-Detected Incident Clusters (≥50% symptom overlap, same component &amp; version)
            </h3>
            {clusters.length > 0 ? (
              <div className="space-y-2.5">
                {clusters.map((cl, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-amber-200 dark:border-amber-900/60 bg-amber-50/50 dark:bg-amber-950/20 p-3 flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <div className="text-xs font-bold">
                        Component: <span className="font-mono">{cl.component || 'unknown'}</span> · Version:{' '}
                        <span className="font-mono">{cl.version || 'any'}</span>
                      </div>
                      <div className="flex flex-wrap gap-1.5 mt-1.5">
                        {cl.case_ids.map((cid) => (
                          <button
                            key={cid}
                            type="button"
                            onClick={() => onInspectId(cid)}
                            className="inline-flex items-center gap-1 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 px-2 py-0.5 font-mono text-xs font-semibold text-brand-700 dark:text-sky-300 hover:border-brand-400"
                          >
                            {cid}
                            <ExternalLink className="w-3 h-3 opacity-60" />
                          </button>
                        ))}
                      </div>
                    </div>
                    {cl.case_ids.length >= 2 && (
                      <button
                        type="button"
                        onClick={() => {
                          setCaseA(cl.case_ids[0]);
                          setCaseB(cl.case_ids[1]);
                          setNote(`Clustered ${cl.component} (${cl.version || 'unknown'}) peer incident`);
                        }}
                        className="rounded-lg border border-amber-400 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-semibold hover:bg-amber-50"
                      >
                        Pre-fill Linker
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No multi-case clusters detected across current open cases.</p>
            )}
          </div>

          {/* Open Cases Table */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Open Cases ({openCases.length})
              </h3>
            </div>
            <div className="divide-y divide-slate-100 dark:divide-slate-800 max-h-[460px] overflow-y-auto">
              {openCases.map((c) => {
                const cid = String(c.case_id);
                return (
                  <div key={cid} className="p-3.5 hover:bg-slate-50 dark:hover:bg-slate-800/40 transition flex items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => onInspectId(cid)}
                          className="font-mono text-xs font-extrabold text-brand-700 dark:text-sky-300 hover:underline"
                        >
                          {cid}
                        </button>
                        <SeverityBadge severity={c.severity as string | undefined} />
                        <span className="font-mono text-[11px] text-slate-500">
                          {String(c.component || 'unknown')} · {String(c.product_version || 'unknown')}
                        </span>
                        {Boolean(c.owner) && <span className="text-[11px] text-slate-500">Owner: {String(c.owner)}</span>}
                      </div>
                      <p className="text-xs text-slate-700 dark:text-slate-300">{String(c.symptoms || '')}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => (caseA ? setCaseB(cid) : setCaseA(cid))}
                      className="shrink-0 rounded border border-slate-200 dark:border-slate-700 px-2 py-1 text-[11px] font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      Select
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: SLA & Duplicate Linker */}
        <div className="lg:col-span-5 space-y-5">
          {/* SLA Board */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-rose-500" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                SLA Deadline Monitor
              </h3>
            </div>
            {slas.length > 0 ? (
              <div className="space-y-2">
                {slas.map((s) => (
                  <div key={s.case_id} className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-xs">
                    <button type="button" onClick={() => onInspectId(s.case_id)} className="font-mono font-bold underline">
                      {s.case_id}
                    </button>
                    <span
                      className={`font-semibold ${
                        s.status === 'overdue'
                          ? 'text-rose-600'
                          : s.status === 'due within 4 hours'
                          ? 'text-amber-600'
                          : 'text-emerald-600'
                      }`}
                    >
                      {s.status} ({s.hours_remaining}h)
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">{overview?.sla_note || 'No open cases with timezone-aware SLA deadlines.'}</p>
            )}
          </div>

          {/* Duplicate Case Linker */}
          <form
            onSubmit={handleLink}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
          >
            <div className="flex items-center gap-2">
              <GitMerge className="w-4 h-4 text-brand-600 dark:text-sky-400" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Link Duplicate Open Cases
              </h3>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">Primary Case ID</label>
                <select
                  value={caseA}
                  onChange={(e) => setCaseA(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs font-mono"
                >
                  <option value="">Select open case...</option>
                  {openCases.map((c) => (
                    <option key={String(c.case_id)} value={String(c.case_id)}>
                      {String(c.case_id)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 mb-1">Peer Case ID</label>
                <select
                  value={caseB}
                  onChange={(e) => setCaseB(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs font-mono"
                >
                  <option value="">Select peer case...</option>
                  {openCases.map((c) => (
                    <option key={String(c.case_id)} value={String(c.case_id)}>
                      {String(c.case_id)}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Evidence Note</label>
              <textarea
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Shared error signature, same regression window, etc..."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
            </div>

            {linkError && (
              <div className="flex items-start gap-1.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 p-2 text-xs text-rose-700 dark:text-rose-300">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{linkError}</span>
              </div>
            )}
            {linkSuccess && (
              <div className="flex items-center gap-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 p-2 text-xs text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Duplicate link saved.</span>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || !caseA || !caseB || !note.trim()}
              className="w-full rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white py-2 text-xs font-semibold"
            >
              {submitting ? 'Linking...' : 'Save Duplicate Link'}
            </button>

            {dupes.length > 0 && (
              <div className="pt-3 border-t border-slate-100 dark:border-slate-800 space-y-2">
                <div className="text-[11px] font-bold uppercase text-slate-500">Recorded Duplicate Links</div>
                {dupes.map((d, i) => (
                  <div key={i} className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-2.5 text-xs space-y-1">
                    <div className="flex items-center justify-between font-mono font-bold">
                      <span>
                        <button type="button" onClick={() => onInspectId(d.case_id)} className="underline">
                          {d.case_id}
                        </button>
                        {' ↔ '}
                        <button type="button" onClick={() => onInspectId(d.peer_id)} className="underline">
                          {d.peer_id}
                        </button>
                      </span>
                      <span className="text-[10px] font-normal text-slate-400">{d.actor}</span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-300">{d.note}</p>
                  </div>
                ))}
              </div>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
