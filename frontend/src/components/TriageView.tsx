import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Clock,
  Copy,
  Download,
  Filter,
  GitMerge,
  Mail,
  Radar,
  Search,
  ShieldAlert,
  Sparkles,
  Zap,
} from 'lucide-react';
import type { RecordFacets, SignalOverrides, TriageFilters, TriageResult } from '../types';
import { PrecedentCard } from './PrecedentCard';
import { SignalsPanel } from './SignalsPanel';
import { FeedbackPanel } from './FeedbackPanel';
import { buildEmailDraft, buildGroundedReportText, downloadBlob } from '../utils/export';
import { api } from '../api';
import { SeverityBadge } from './Badge';

interface TriageViewProps {
  token: string;
  query: string;
  onChangeQuery: (q: string) => void;
  version: string;
  onChangeVersion: (v: string) => void;
  component: string;
  onChangeComponent: (c: string) => void;
  filters: TriageFilters;
  onChangeFilters: (f: TriageFilters) => void;
  facets: RecordFacets | null;
  result: TriageResult | null;
  loading: boolean;
  error: string | null;
  onSubmitSearch: (overrideQuery?: string, signalOverrides?: SignalOverrides | null, aiSearch?: boolean) => void;
  onInspectId: (recordId: string) => void;
  onQuickLinkDuplicate: (caseId: string) => void;
  onFeedbackSaved: () => void;
}

const AI_SEARCH_MESSAGES = {
  grounded: 'Excerpts from related records. Use the citations to check applicability to this ticket.',
  local_evidence: 'Groq selected no citations. These excerpts passed the local relevance checks.',
  lookup: 'Record ID lookup used the local index.',
  catalog: 'The catalog lists all matching records from the team database.',
  not_configured: 'Groq is not configured. These excerpts passed the local relevance checks.',
  insufficient_evidence: 'No sufficiently relevant evidence was found for this query. Try a case ID, an exact error code, or a more specific symptom.',
  unavailable: 'Groq could not return valid citations. These excerpts passed the local relevance checks.',
};

const EXAMPLES = [
  { label: 'CASE-8934', query: 'CASE-8934', version: '', component: '' },
  { label: 'BUG-3312', query: 'BUG-3312', version: '', component: '' },
  { label: 'PB-515', query: 'PB-515', version: '', component: '' },
  { label: 'pool_size', query: 'pool_size', version: '', component: '' },
  {
    label: 'Gateway v4.2 Stall',
    query: 'Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning.',
    version: 'v4.2',
    component: 'gateway',
  },
  {
    label: 'Concurrent Reset',
    query: 'Intermittent sync failures with connection reset on our gateway nodes.',
    version: '',
    component: '',
  },
  {
    label: 'Novel v5.0 Anomaly',
    query: 'Completely novel storage anomaly on v5.0 with strange memory leaks.',
    version: 'v5.0',
    component: 'storage',
  },
];

export function TriageView({
  token,
  query,
  onChangeQuery,
  version,
  onChangeVersion,
  component,
  onChangeComponent,
  filters,
  onChangeFilters,
  facets,
  result,
  loading,
  error,
  onSubmitSearch,
  onInspectId,
  onQuickLinkDuplicate,
  onFeedbackSaved,
}: TriageViewProps) {
  const [showFilters, setShowFilters] = useState(false);
  const [aiSearch, setAiSearch] = useState(false);
  const [resultsPage, setResultsPage] = useState(0);
  const [catalogExportError, setCatalogExportError] = useState('');
  const [exportingCatalog, setExportingCatalog] = useState(false);
  useEffect(() => setResultsPage(0), [result]);
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [minConfidence, setMinConfidence] = useState<number>(0);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [sortBy, setSortBy] = useState<'default' | 'confidence' | 'ml' | 'date'>('default');
  const [checkedStepsByCard, setCheckedStepsByCard] = useState<Record<string, string[]>>({});
  const [feedbackRecordId, setFeedbackRecordId] = useState<string>('NONE');
  const [copiedReport, setCopiedReport] = useState(false);

  const looksLikeId = useMemo(
    () => /^\s*(?:CASE|BUG|PB)-[\w.-]+\s*$/i.test(query),
    [query]
  );

  const activeFilterCount = Object.values(filters).filter(Boolean).length;

  const toggleStep = (recordId: string, step: string) => {
    setCheckedStepsByCard((prev) => {
      const current = prev[recordId] || [];
      const next = current.includes(step) ? current.filter((s) => s !== step) : [...current, step];
      return { ...prev, [recordId]: next };
    });
  };

  const cards = result?.precedent_cards || [];
  const aiAbstained = result?.ai_search?.status === 'insufficient_evidence';
  const hits = aiAbstained ? [] : result?.search_hits || [];
  const pageSize = 25;
  const exportCatalog = async () => {
    setExportingCatalog(true);
    setCatalogExportError('');
    try {
      const records = await api.records(token);
      const ids = new Set(hits.map((hit) => `${hit.source}/${hit.record_id}`));
      const matching = {
        cases: records.cases.filter((row) => ids.has(`cases/${row.case_id}`)),
        bugs: records.bugs.filter((row) => ids.has(`bugs/${row.bug_id}`)),
        playbooks: records.playbooks.filter((row) => ids.has(`playbooks/${row.playbook_id}`)),
      };
      downloadBlob('matching-records.json', JSON.stringify(matching, null, 2), 'application/json');
    } catch (error) {
      setCatalogExportError(error instanceof Error ? error.message : 'Could not download records.');
    } finally {
      setExportingCatalog(false);
    }
  };

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = { ALL: cards.length };
    for (const c of cards) {
      counts[c.category_label] = (counts[c.category_label] || 0) + 1;
    }
    return counts;
  }, [cards]);

  const filteredCards = useMemo(() => {
    let list = cards.filter((c) => {
      if (categoryFilter !== 'ALL' && c.category_label !== categoryFilter) return false;
      if (c.confidence < minConfidence) return false;
      if (verifiedOnly && !['confirmed', 'approved', 'verified'].includes(c.verification_status.toLowerCase())) {
        return false;
      }
      return true;
    });
    if (sortBy === 'confidence') {
      list = [...list].sort((a, b) => b.confidence - a.confidence);
    } else if (sortBy === 'ml') {
      list = [...list].sort((a, b) => (b.learned_relevance ?? -1) - (a.learned_relevance ?? -1));
    } else if (sortBy === 'date') {
      list = [...list].sort((a, b) => (b.created_date || '').localeCompare(a.created_date || ''));
    }
    return list;
  }, [cards, categoryFilter, minConfidence, verifiedOnly, sortBy]);

  const verifiedCount = cards.filter((c) =>
    ['confirmed', 'approved', 'verified'].includes((c.verification_status || '').toLowerCase())
  ).length;
  const topConfidence = cards.reduce((m, c) => Math.max(m, c.confidence), 0);
  const alertCount = result?.concurrent_incident_alerts?.length || 0;

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmitSearch(undefined, undefined, aiSearch);
  };

  const handleCopyReport = () => {
    if (!result) return;
    navigator.clipboard.writeText(buildGroundedReportText(result));
    setCopiedReport(true);
    setTimeout(() => setCopiedReport(false), 1800);
  };

  return (
    <div className="space-y-5">
      {/* Unified Intake Card */}
      <form
        onSubmit={handleFormSubmit}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 sm:p-5 shadow-sm space-y-3.5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Unified Lookup &amp; Triage Input
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                looksLikeId
                  ? 'bg-brand-100 text-brand-700 dark:bg-sky-950 dark:text-sky-300'
                  : 'bg-teal-50 text-teal-700 dark:bg-teal-950 dark:text-teal-300'
              }`}
            >
              {looksLikeId ? 'ID Lookup Mode' : 'Symptom Triage Mode'}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] text-slate-400 mr-1">Examples:</span>
            {EXAMPLES.map((ex) => (
              <button
                key={ex.label}
                type="button"
                onClick={() => {
                  onChangeQuery(ex.query);
                  onChangeVersion(ex.version);
                  onChangeComponent(ex.component);
                  onSubmitSearch(ex.query, undefined, aiSearch);
                }}
                className="rounded-full border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 hover:border-brand-400 px-2.5 py-0.5 text-[11px] font-medium text-slate-700 dark:text-slate-300 transition"
              >
                {ex.label}
              </button>
            ))}
          </div>
        </div>

        <textarea
          rows={3}
          value={query}
          onChange={(e) => onChangeQuery(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
              e.preventDefault();
              onSubmitSearch(undefined, undefined, aiSearch);
            }
          }}
          placeholder="Enter a record ID (e.g. CASE-8934, BUG-3312, PB-515) or describe customer symptoms, versions, error codes, and affected systems... (Ctrl+Enter to run)"
          className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950/50 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        />

        <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
          <div className="sm:col-span-4">
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Product Version (optional)</label>
            <input
              list="facet-versions"
              value={version}
              onChange={(e) => onChangeVersion(e.target.value)}
              placeholder="e.g. v4.2"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs"
            />
            <datalist id="facet-versions">
              {(facets?.versions || []).map((v) => (
                <option key={v} value={v} />
              ))}
            </datalist>
          </div>

          <div className="sm:col-span-4">
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Component (optional)</label>
            <input
              list="facet-components"
              value={component}
              onChange={(e) => onChangeComponent(e.target.value)}
              placeholder="e.g. gateway, storage, auth"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs"
            />
            <datalist id="facet-components">
              {(facets?.components || []).map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </div>

          <div className="sm:col-span-4 flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowFilters(!showFilters)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                showFilters || activeFilterCount > 0
                  ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-sky-950/60 dark:text-sky-300'
                  : 'border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800'
              }`}
            >
              <Filter className="w-3.5 h-3.5" />
              <span>Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ''}</span>
            </button>

            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white px-4 py-2 text-xs font-bold shadow-sm transition"
            >
              <Search className="w-3.5 h-3.5" />
              <span>{loading ? 'Searching...' : 'Search Evidence'}</span>
            </button>
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
          <input type="checkbox" checked={aiSearch} onChange={(event) => setAiSearch(event.target.checked)} />
          Use Groq AI search (sends the query and selected record excerpts to Groq)
        </label>

        {/* Dynamic DB-Backed Advanced Filters */}
        {showFilters && (
          <div className="pt-3 border-t border-slate-200 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Owner</label>
              <input
                list="facet-owners"
                value={filters.owner || ''}
                onChange={(e) => onChangeFilters({ ...filters, owner: e.target.value })}
                placeholder="Any owner"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
              <datalist id="facet-owners">
                {(facets?.owners || []).map((o) => (
                  <option key={o} value={o} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Customer</label>
              <input
                list="facet-customers"
                value={filters.customer || ''}
                onChange={(e) => onChangeFilters({ ...filters, customer: e.target.value })}
                placeholder="Any customer"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
              <datalist id="facet-customers">
                {(facets?.customers || []).map((c) => (
                  <option key={c} value={c} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Severity</label>
              <select
                value={filters.severity || ''}
                onChange={(e) => onChangeFilters({ ...filters, severity: e.target.value })}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              >
                <option value="">All severities</option>
                {(facets?.severities?.length ? facets.severities : ['S1', 'S2', 'S3', 'S4']).map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Deployment</label>
              <select
                value={filters.deployment_type || ''}
                onChange={(e) => onChangeFilters({ ...filters, deployment_type: e.target.value })}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              >
                <option value="">All deployments</option>
                {(facets?.deployment_types?.length
                  ? facets.deployment_types
                  : ['kubernetes', 'docker', 'on-prem', 'cloud', 'aws', 'azure', 'gcp']
                ).map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Environment</label>
              <input
                list="facet-envs"
                value={filters.environment || ''}
                onChange={(e) => onChangeFilters({ ...filters, environment: e.target.value })}
                placeholder="prod, staging, dev..."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
              <datalist id="facet-envs">
                {(facets?.environments || []).map((env) => (
                  <option key={env} value={env} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Root Cause Category</label>
              <input
                list="facet-rc"
                value={filters.root_cause_category || ''}
                onChange={(e) => onChangeFilters({ ...filters, root_cause_category: e.target.value })}
                placeholder="configuration, network..."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
              <datalist id="facet-rc">
                {(facets?.root_cause_categories || []).map((rc) => (
                  <option key={rc} value={rc} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Tag</label>
              <input
                list="facet-tags"
                value={filters.tag || ''}
                onChange={(e) => onChangeFilters({ ...filters, tag: e.target.value })}
                placeholder="Filter by tag"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              />
              <datalist id="facet-tags">
                {(facets?.tags || []).map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            </div>

            <div className="flex items-end">
              <button
                type="button"
                onClick={() => onChangeFilters({})}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Clear All Filters
              </button>
            </div>
          </div>
        )}
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 dark:border-rose-900 dark:bg-rose-950/50 p-4 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Results Workspace */}
      {result?.mode === 'catalog' || hits.length > 0 ? (
        <section className="rounded-xl border border-slate-200 dark:border-slate-700 p-4 space-y-3">
          <h2 className="font-bold">{hits.length} matching records</h2>
          {result?.mode === 'catalog' && hits.length > 0 && (
            <button type="button" onClick={exportCatalog} disabled={exportingCatalog} className="text-sm underline">
              {exportingCatalog ? 'Preparing download…' : 'Download matching records as JSON'}
            </button>
          )}
          {catalogExportError && result?.mode === 'catalog' && <p role="alert">{catalogExportError}</p>}
          {hits.length === 0 && <p className="text-sm text-slate-500">No records match these filters.</p>}
          <ul className="divide-y divide-slate-200 dark:divide-slate-800">
            {hits.slice(resultsPage * pageSize, (resultsPage + 1) * pageSize).map((hit) => (
              <li key={`${hit.source}-${hit.record_id}`} className="py-2 text-sm">
                <button type="button" className="font-semibold underline" onClick={() => onInspectId(hit.record_id)}>
                  {hit.record_id}
                </button>
                <span className="ml-2">{[hit.title, hit.status].filter(Boolean).join(' · ')}</span>
                {typeof hit.confidence === 'number' && (
                  <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold tabular-nums dark:bg-slate-800">
                    Match confidence {hit.confidence}/100
                  </span>
                )}
                {hit.why_matched && (
                  <div className="mt-1 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                    <p><strong>Recorded symptoms</strong> {Array.isArray(hit.symptoms) ? hit.symptoms.join(' · ') : hit.symptoms || 'Unavailable in the source'}</p>
                    <p><strong>Why this matched</strong> {hit.why_matched.join(' · ')}</p>
                  </div>
                )}
              </li>
            ))}
          </ul>
          {hits.length > pageSize && (
            <nav aria-label="Matching record pages" className="flex gap-3 text-sm">
              <button type="button" className="underline disabled:opacity-40" disabled={resultsPage === 0}
                onClick={() => setResultsPage(resultsPage - 1)}>Previous</button>
              <span>{resultsPage + 1} / {Math.ceil(hits.length / pageSize)}</span>
              <button type="button" className="underline disabled:opacity-40" disabled={(resultsPage + 1) * pageSize >= hits.length}
                onClick={() => setResultsPage(resultsPage + 1)}>Next</button>
            </nav>
          )}
        </section>
      ) : null}

      {aiAbstained ? (
        <p role="status" className="rounded-xl border border-slate-200 dark:border-slate-700 p-4 text-sm">
          {AI_SEARCH_MESSAGES.insufficient_evidence}
        </p>
      ) : result?.mode === 'catalog' ? null : result ? (
        <div className="space-y-5">
          {/* Metric Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Precedents</div>
              <div className="text-xl font-extrabold mt-0.5 tabular-nums">{cards.length}</div>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Verified</div>
              <div className="text-xl font-extrabold mt-0.5 tabular-nums text-emerald-600 dark:text-emerald-400">{verifiedCount}</div>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Top Score</div>
              <div className="text-xl font-extrabold mt-0.5 tabular-nums">{topConfidence}/100</div>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Peer Alerts</div>
              <div className={`text-xl font-extrabold mt-0.5 tabular-nums ${alertCount > 0 ? 'text-amber-600' : ''}`}>
                {alertCount}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Candidates</div>
              <div className="text-xl font-extrabold mt-0.5 tabular-nums">{result.retrieval_summary?.total_candidates ?? 0}</div>
            </div>
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3.5">
              <div className="text-[11px] font-bold uppercase text-slate-500">Runtime</div>
              <div className="flex items-center gap-1.5 mt-0.5">
                <span className="text-xl font-extrabold tabular-nums">{result.elapsed_ms ?? '-'}ms</span>
                {result.cache_hit && (
                  <span className="rounded bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 px-1.5 py-0.5 text-[10px] font-bold">
                    CACHE
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Stage-1 Signals + Live Override Editor */}
          <SignalsPanel
            signals={result.signals}
            activeOverrides={result.input_context?.signal_overrides}
            onApplyOverrides={(ov) => onSubmitSearch(result.query, ov, aiSearch)}
            loading={loading}
          />

          {/* Guardrails & Alerts */}
          {result.ai_search && (
            <section className="rounded-xl border border-slate-200 dark:border-slate-700 p-4 space-y-2">
              <h2 className="font-bold">Groq AI search</h2>
              <p className="text-sm text-slate-600 dark:text-slate-300">{AI_SEARCH_MESSAGES[result.ai_search.status]}</p>
              {result.ai_search.explanations?.map((explanation) => (
                <article key={explanation.record_id} className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 space-y-2 text-sm">
                  <h3 className="font-semibold">
                    {result.ai_search?.status === 'grounded' ? 'Why Groq selected' : 'Why this matched'}{' '}
                    <button type="button" className="underline" onClick={() => onInspectId(explanation.record_id)}>
                      {explanation.record_id}
                    </button>
                  </h3>
                  <p>Local relevance {explanation.confidence}/100 · {explanation.verification}</p>
                  {explanation.exact_error_match && <p>The ticket and record share an exact error signature.</p>}
                  {explanation.context.map(({ field, ticket, record }) => (
                    <p key={field}>{field === 'product_version' ? 'Product version' : 'Component'} · Ticket {String(ticket)} · Record {String(record)}</p>
                  ))}
                  {explanation.evidence.map(({ field, text, shared_terms }, index) => (
                    <div key={index} className="border-l-2 border-brand-500 pl-3">
                      <p className="font-medium">{field.replace(/_/g, ' ')}</p>
                      <blockquote className="whitespace-pre-wrap break-words">{text}</blockquote>
                      <p className="text-xs text-slate-500">
                        {shared_terms.length ? `Shared search terms · ${shared_terms.join(', ')}` : 'Matched an error signature from the query.'}
                      </p>
                    </div>
                  ))}
                  {explanation.differences.length > 0 && (
                    <ul className="list-disc pl-5">
                      {explanation.differences.map((note, index) => <li key={index}>{note}</li>)}
                    </ul>
                  )}
                </article>
              ))}
              {!result.ai_search.explanations && result.ai_search.citations.map(({ record_id, field, text }, index) => (
                <div key={index} className="border-l-2 border-brand-500 pl-3 text-sm">
                  <button type="button" className="font-semibold underline" onClick={() => onInspectId(record_id)}>
                    {record_id}
                  </button>
                  <span className="ml-2 text-slate-500">{field.replace(/_/g, ' ')}</span>
                  <blockquote className="whitespace-pre-wrap break-words">{text}</blockquote>
                </div>
              ))}
            </section>
          )}

          {result.mode === 'lookup' ? (
            <div className="rounded-xl border border-sky-200 bg-sky-50 dark:border-sky-900 dark:bg-sky-950/40 px-4 py-3 text-xs text-sky-900 dark:text-sky-200 flex items-center gap-2">
              <Sparkles className="w-4 h-4 shrink-0 text-sky-600" />
              <span>
                <strong>Exact Record Lookup Mode:</strong> Exact identity is separate from whether a documented fix applies to a new problem.
              </span>
            </div>
          ) : result.novel_issue ? (
            <div className="rounded-xl border border-amber-300 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/40 px-4 py-3.5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2.5">
              <ShieldAlert className="w-5 h-5 shrink-0 text-amber-600 mt-0.5" />
              <div>
                <div className="font-bold text-sm">Novel-Issue Guardrail Active</div>
                <p className="mt-0.5">
                  No strong verified precedent reached the confirmation threshold (≥60 with verified resolution). Treat surfaced cards as investigation leads or diagnostic collection guidance — do not assume an unverified root cause.
                </p>
              </div>
            </div>
          ) : null}

          {result.concurrent_incident_alerts?.length > 0 && (
            <div className="space-y-2">
              {result.concurrent_incident_alerts.map((alert) => (
                <div
                  key={alert.case_id}
                  className="rounded-xl border border-amber-300 dark:border-amber-800 bg-gradient-to-r from-amber-50 to-orange-50/60 dark:from-amber-950/50 dark:to-orange-950/30 p-4 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Radar className="w-4 h-4 text-amber-600 animate-pulse" />
                      <span className="text-xs font-bold uppercase tracking-wider text-amber-800 dark:text-amber-300">
                        Possible Concurrent Incident
                      </span>
                      <button
                        type="button"
                        onClick={() => onInspectId(alert.case_id)}
                        className="font-mono text-xs font-extrabold underline text-amber-900 dark:text-amber-200"
                      >
                        {alert.case_id}
                      </button>
                      <SeverityBadge severity={alert.severity} />
                      <span className="text-xs text-slate-600 dark:text-slate-300">
                        Owner: <strong>{alert.owner}</strong>
                      </span>
                    </div>
                    <p className="text-xs text-slate-800 dark:text-slate-200">{alert.symptoms}</p>
                    <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                      <span className="text-[11px] text-slate-500">Shared signals:</span>
                      {alert.shared_signals.map((sig) => (
                        <span key={sig} className="rounded bg-white/80 dark:bg-slate-900/70 border border-amber-200 dark:border-amber-800 px-1.5 py-0.5 font-mono text-[10px]">
                          {sig}
                        </span>
                      ))}
                      {alert.linked_bugs?.map((b) => (
                        <button
                          key={b.bug_id}
                          type="button"
                          onClick={() => onInspectId(b.bug_id)}
                          className="rounded bg-indigo-100 dark:bg-indigo-900/60 text-indigo-800 dark:text-indigo-200 px-1.5 py-0.5 font-mono text-[10px] font-semibold"
                        >
                          {b.bug_id} ({b.status})
                        </button>
                      ))}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onQuickLinkDuplicate(alert.case_id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-amber-400 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold text-amber-900 dark:text-amber-200 hover:bg-amber-50"
                  >
                    <GitMerge className="w-3.5 h-3.5" />
                    <span>Link Duplicate</span>
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Main 2-column Result Workspace */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
            {/* Evidence Column */}
            <div className="xl:col-span-8 space-y-4">
              {/* Dynamic Card Filter Toolbar */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {['ALL', 'Resolved Case', 'Known Bug', 'Playbook', 'Active Case'].map((cat) => {
                    const count = categoryCounts[cat] || 0;
                    if (cat !== 'ALL' && count === 0) return null;
                    return (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => setCategoryFilter(cat)}
                        className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                          categoryFilter === cat
                            ? 'bg-brand-600 text-white'
                            : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                        }`}
                      >
                        {cat === 'ALL' ? 'All' : cat} ({count})
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <label className="inline-flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={verifiedOnly}
                      onChange={(e) => setVerifiedOnly(e.target.checked)}
                      className="rounded text-brand-600"
                    />
                    <span className="font-medium">Verified only</span>
                  </label>

                  <div className="flex items-center gap-1.5">
                    <span className="text-slate-500">Min:</span>
                    <input
                      type="range"
                      min={0}
                      max={80}
                      step={10}
                      value={minConfidence}
                      onChange={(e) => setMinConfidence(Number(e.target.value))}
                      className="w-16 accent-brand-600"
                    />
                    <span className="font-mono font-semibold w-7">{minConfidence}</span>
                  </div>

                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                    className="rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1 text-xs font-medium"
                  >
                    <option value="default">Sort: Guardrail Rank</option>
                    <option value="confidence">Sort: Confidence</option>
                    <option value="ml">Sort: Learned Relevance</option>
                    <option value="date">Sort: Newest</option>
                  </select>
                </div>
              </div>

              {filteredCards.length > 0 ? (
                <div className="space-y-3.5">
                  {filteredCards.map((card) => (
                    <PrecedentCard
                      key={card.record_id}
                      card={card}
                      isLookup={result.mode === 'lookup'}
                      checkedSteps={checkedStepsByCard[card.record_id] || []}
                      onToggleStep={toggleStep}
                      onInspectId={onInspectId}
                      onSelectForFeedback={(id) => setFeedbackRecordId(id)}
                    />
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                  {cards.length === 0
                    ? 'No matching records found. Check the ID or add symptoms and component context.'
                    : 'No precedent cards match the current confidence/category filters.'}
                </div>
              )}
            </div>

            {/* Context & Action Sidebar Column */}
            <div className="xl:col-span-4 space-y-4">
              {/* Operational Insights */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-amber-500" />
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                    Operational Routing &amp; Hints
                  </h3>
                </div>
                {result.mode === 'lookup' ? (
                  <p className="text-xs text-slate-500">
                    Operational severity &amp; routing hints apply to problem descriptions, not ID lookups.
                  </p>
                ) : (
                  <div className="space-y-2.5 text-xs">
                    <div className="flex items-center justify-between rounded-lg bg-slate-50 dark:bg-slate-800/60 p-2.5">
                      <span className="text-slate-500">Suggested Team</span>
                      <span className="font-bold text-slate-800 dark:text-slate-100">{result.insights.suggested_team}</span>
                    </div>
                    <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-2.5 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-slate-500">Suggested Severity</span>
                        <span className="font-bold text-slate-800 dark:text-slate-100">{result.insights.suggested_severity}</span>
                      </div>
                      <p className="text-[11px] text-slate-500">{result.insights.severity_reason}</p>
                    </div>

                    {result.insights.incident_clusters?.length > 0 && (
                      <div>
                        <div className="text-[11px] font-semibold text-slate-500 mb-1">Active Incident Clusters</div>
                        <div className="space-y-1">
                          {result.insights.incident_clusters.map((cl, idx) => (
                            <div key={idx} className="rounded border border-slate-200 dark:border-slate-800 px-2.5 py-1.5">
                              <div className="font-semibold">
                                {cl.component} ({cl.version || 'any'})
                              </div>
                              <div className="flex flex-wrap gap-1 mt-1">
                                {cl.case_ids.map((cid) => (
                                  <button
                                    key={cid}
                                    type="button"
                                    onClick={() => onInspectId(cid)}
                                    className="font-mono text-[10px] underline text-brand-600 dark:text-sky-400"
                                  >
                                    {cid}
                                  </button>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {result.insights.sla?.length > 0 && (
                      <div>
                        <div className="text-[11px] font-semibold text-slate-500 mb-1 flex items-center gap-1">
                          <Clock className="w-3 h-3" /> SLA Deadlines
                        </div>
                        <div className="space-y-1">
                          {result.insights.sla.slice(0, 5).map((s) => (
                            <div key={s.case_id} className="flex items-center justify-between text-[11px] px-2 py-1 rounded bg-slate-50 dark:bg-slate-800">
                              <button type="button" onClick={() => onInspectId(s.case_id)} className="font-mono font-bold underline">
                                {s.case_id}
                              </button>
                              <span className={s.status === 'overdue' ? 'text-rose-600 font-bold' : 'text-amber-600 font-semibold'}>
                                {s.status} ({s.hours_remaining}h)
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Export & Copy Toolbar */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Export Grounded Report
                </h3>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={handleCopyReport}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 px-3 py-2 text-xs font-semibold"
                  >
                    {copiedReport ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedReport ? 'Copied!' : 'Copy Report'}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadBlob('triage-report.txt', buildGroundedReportText(result), 'text/plain')}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 px-3 py-2 text-xs font-semibold"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Text (.txt)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadBlob('triage-report.json', JSON.stringify(result, null, 2), 'application/json')}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 px-3 py-2 text-xs font-semibold"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>JSON (.json)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadBlob('triage-report.eml', buildEmailDraft(result), 'message/rfc822')}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 px-3 py-2 text-xs font-semibold"
                  >
                    <Mail className="w-3.5 h-3.5" />
                    <span>Email (.eml)</span>
                  </button>
                </div>
              </div>

              {/* Feedback Form */}
              <FeedbackPanel
                token={token}
                result={result}
                selectedRecordId={feedbackRecordId}
                onChangeRecordId={setFeedbackRecordId}
                checkedStepsByCard={checkedStepsByCard}
                onSaved={onFeedbackSaved}
              />
            </div>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-800 bg-white/70 dark:bg-slate-900/50 p-10 text-center space-y-2">
          <AlertTriangle className="w-8 h-8 text-brand-500 mx-auto opacity-80" />
          <h3 className="text-base font-bold">Ready for Support Triage &amp; Precedent Search</h3>
          <p className="text-xs text-slate-500 max-w-lg mx-auto">
            Enter a record ID like <code className="font-mono font-semibold">CASE-8934</code>, <code className="font-mono font-semibold">BUG-3312</code>, or <code className="font-mono font-semibold">PB-515</code>, describe customer symptoms, or click one of the example pills above.
          </p>
        </div>
      )}
    </div>
  );
}
