import React, { useEffect, useMemo, useState } from 'react';
import { Database, Search, ExternalLink, ArrowUpDown } from 'lucide-react';
import type { RecordsResponse } from '../types';
import { SeverityBadge, VerificationBadge } from './Badge';

interface KnowledgeExplorerViewProps {
  records: RecordsResponse | null;
  loading: boolean;
  onInspectRecord: (source: 'cases' | 'bugs' | 'playbooks', data: Record<string, unknown>) => void;
  onTriageId: (id: string) => void;
}

type SourceFilter = 'all' | 'cases' | 'bugs' | 'playbooks';

export function KnowledgeExplorerView({
  records,
  loading,
  onInspectRecord,
  onTriageId,
}: KnowledgeExplorerViewProps) {
  const [source, setSource] = useState<SourceFilter>('all');
  const [search, setSearch] = useState('');
  const [component, setComponent] = useState('');
  const [version, setVersion] = useState('');
  const [status, setStatus] = useState('');
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(0);
  const pageSize = 50;
  useEffect(() => setPage(0), [records, source, search, component, version, status, sortAsc]);

  const combined = useMemo(() => {
    if (!records) return [];
    const items: Array<{ source: 'cases' | 'bugs' | 'playbooks'; id: string; data: Record<string, unknown> }> = [];
    if (source === 'all' || source === 'cases') {
      for (const c of records.cases) items.push({ source: 'cases', id: String(c.case_id), data: c });
    }
    if (source === 'all' || source === 'bugs') {
      for (const b of records.bugs) items.push({ source: 'bugs', id: String(b.bug_id), data: b });
    }
    if (source === 'all' || source === 'playbooks') {
      for (const p of records.playbooks) items.push({ source: 'playbooks', id: String(p.playbook_id), data: p });
    }

    const terms = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const filtered = items.filter(({ id, data }) => {
      if (component && String(data.component || '') !== component) return false;
      if (version && String(data.product_version || '') !== version) return false;
      if (status && String(data.status || '') !== status) return false;
      if (!terms.length) return true;
      const text = `${id} ${JSON.stringify(data)}`.toLowerCase();
      return terms.every((term) => text.includes(term));
    });

    filtered.sort((a, b) => {
      const da = String(a.data.created_date || '');
      const db = String(b.data.created_date || '');
      return sortAsc ? da.localeCompare(db) : db.localeCompare(da);
    });
    return filtered;
  }, [records, source, search, component, version, status, sortAsc]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold tracking-tight flex items-center gap-2">
            <Database className="w-5 h-5 text-brand-600 dark:text-sky-400" />
            <span>Team Knowledge Base Explorer</span>
          </h2>
          <p className="text-xs text-slate-500">
            Browse, filter, and inspect all SQLite-persisted cases, engineering bugs, and playbooks.
          </p>
        </div>
        {records && (
          <div className="flex flex-wrap gap-1.5 text-xs">
            {[
              { id: 'all', label: `All (${records.counts.cases + records.counts.bugs + records.counts.playbooks})` },
              { id: 'cases', label: `Cases (${records.counts.cases})` },
              { id: 'bugs', label: `Bugs (${records.counts.bugs})` },
              { id: 'playbooks', label: `Playbooks (${records.counts.playbooks})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setSource(tab.id as SourceFilter)}
                className={`rounded-lg px-3 py-1.5 font-semibold transition ${
                  source === tab.id
                    ? 'bg-brand-600 text-white'
                    : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Filter Bar */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5 grid grid-cols-1 sm:grid-cols-12 gap-2.5">
        <div className="sm:col-span-5 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Full-text filter across IDs, symptoms, errors, steps, tags..."
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 pl-9 pr-3 py-2 text-xs"
          />
        </div>
        <div className="sm:col-span-2">
          <select
            value={component}
            onChange={(e) => setComponent(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs"
          >
            <option value="">All components</option>
            {(records?.facets.components || []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div className="sm:col-span-2">
          <select
            value={version}
            onChange={(e) => setVersion(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs"
          >
            <option value="">All versions</option>
            {(records?.facets.versions || []).map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        </div>
        <div className="sm:col-span-2">
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs"
          >
            <option value="">All statuses</option>
            {(records?.facets.statuses || []).map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
        <div className="sm:col-span-1">
          <button
            type="button"
            onClick={() => setSortAsc(!sortAsc)}
            title="Toggle date sort order"
            className="w-full h-full inline-flex items-center justify-center rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 py-2"
          >
            <ArrowUpDown className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm overflow-hidden">
        <div className="px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-500 flex justify-between">
          <span>Showing {combined.length} matching records</span>
          {loading && <span>Syncing...</span>}
        </div>
        <div className="overflow-x-auto max-h-[600px] overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="sticky top-0 bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 uppercase">
              <tr>
                <th className="px-4 py-2.5 font-semibold">ID</th>
                <th className="px-3 py-2.5 font-semibold">Type</th>
                <th className="px-3 py-2.5 font-semibold">Version / Component</th>
                <th className="px-3 py-2.5 font-semibold">Status</th>
                <th className="px-4 py-2.5 font-semibold">Summary / Symptoms</th>
                <th className="px-3 py-2.5 font-semibold">Date</th>
                <th className="px-3 py-2.5 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {combined.slice(page * pageSize, (page + 1) * pageSize).map(({ source: src, id, data }) => (
                <tr
                  key={`${src}-${id}`}
                  className="hover:bg-slate-50 dark:hover:bg-slate-800/50 cursor-pointer"
                  onClick={() => onInspectRecord(src, data)}
                >
                  <td className="px-4 py-2.5 font-mono font-bold text-brand-700 dark:text-sky-300 whitespace-nowrap">
                    {id}
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap">
                    <span className="capitalize font-medium text-slate-600 dark:text-slate-300">{src.replace(/s$/, '')}</span>
                    <span className="ml-1.5"><SeverityBadge severity={data.severity as string | undefined} /></span>
                  </td>
                  <td className="px-3 py-2.5 font-mono whitespace-nowrap">
                    {String(data.product_version || '-')} · {String(data.component || '-')}
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap">
                    <VerificationBadge
                      status={String(data.verification_status || data.status || 'unknown')}
                      diagnosticOnly={src === 'playbooks' && data.purpose === 'diagnostic'}
                    />
                  </td>
                  <td className="px-4 py-2.5 max-w-md truncate text-slate-700 dark:text-slate-300">
                    {String(data.title || data.symptoms || data.summary || '')}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-slate-500 whitespace-nowrap">
                    {String(data.created_date || '-')}
                  </td>
                  <td className="px-3 py-2.5 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      onClick={() => onTriageId(id)}
                      className="inline-flex items-center gap-1 rounded border border-slate-200 dark:border-slate-700 px-2 py-1 text-[11px] font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <span>Triage</span>
                      <ExternalLink className="w-3 h-3" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {combined.length > pageSize && (
            <nav aria-label="Knowledge base pages" className="flex justify-center gap-4 px-4 py-2.5 text-xs">
              <button type="button" className="underline disabled:opacity-40" disabled={page === 0}
                onClick={() => setPage(page - 1)}>Previous</button>
              <span>{page * pageSize + 1}–{Math.min((page + 1) * pageSize, combined.length)} of {combined.length}</span>
              <button type="button" className="underline disabled:opacity-40" disabled={(page + 1) * pageSize >= combined.length}
                onClick={() => setPage(page + 1)}>Next</button>
            </nav>
          )}
        </div>
      </div>
    </div>
  );
}
