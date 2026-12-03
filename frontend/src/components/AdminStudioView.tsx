import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  Brain,
  CheckCircle2,
  Link2Off,
  Plus,
  RefreshCw,
  Settings2,
  Sliders,
  Upload,
} from 'lucide-react';
import type { DiagnosticsResponse, EngineConfig, RecordsResponse } from '../types';
import { api } from '../api';

interface AdminStudioViewProps {
  token: string;
  records: RecordsResponse | null;
  config: EngineConfig | null;
  onDataChanged: () => void;
  onInspectId: (recordId: string) => void;
}

const DEFAULT_PLAYBOOK = {
  playbook_id: 'PB-NEW',
  title: '',
  summary: '',
  product_version: '',
  component: '',
  status: 'draft',
  verification_status: 'draft',
  purpose: 'diagnostic',
  resolution_evidence: '',
  actions: [] as string[],
  match_keywords: [] as string[],
};

export function AdminStudioView({
  token,
  records,
  config,
  onDataChanged,
  onInspectId,
}: AdminStudioViewProps) {
  const [diag, setDiag] = useState<DiagnosticsResponse | null>(null);
  const [loadingDiag, setLoadingDiag] = useState(false);

  // JSON importer state
  const [importSource, setImportSource] = useState<'cases' | 'bugs' | 'playbooks'>('cases');
  const [importText, setImportText] = useState('');
  const [importing, setImporting] = useState(false);
  const [importStatus, setImportStatus] = useState<{ ok: boolean; msg: string } | null>(null);

  // Playbook editor state
  const [selectedBookId, setSelectedBookId] = useState<string>('NEW');
  const [bookJson, setBookJson] = useState<string>(JSON.stringify(DEFAULT_PLAYBOOK, null, 2));
  const [approved, setApproved] = useState(false);
  const [savingBook, setSavingBook] = useState(false);
  const [bookStatus, setBookStatus] = useState<{ ok: boolean; msg: string } | null>(null);

  // Model training state
  const [training, setTraining] = useState(false);
  const [trainResult, setTrainResult] = useState<DiagnosticsResponse['model'] | null>(null);

  const loadDiagnostics = async () => {
    setLoadingDiag(true);
    try {
      const data = await api.diagnostics(token);
      setDiag(data);
      setTrainResult(data.model);
    } finally {
      setLoadingDiag(false);
    }
  };

  useEffect(() => {
    loadDiagnostics();
  }, [token]);

  const handleSelectBook = (id: string) => {
    setSelectedBookId(id);
    setBookStatus(null);
    if (id === 'NEW') {
      setBookJson(JSON.stringify(DEFAULT_PLAYBOOK, null, 2));
      setApproved(false);
      return;
    }
    const found = records?.playbooks.find((b) => String(b.playbook_id) === id);
    if (found) {
      setBookJson(JSON.stringify(found, null, 2));
      setApproved(['approved', 'confirmed', 'verified'].includes(String(found.verification_status || '').toLowerCase()));
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setImportText(String(reader.result || ''));
    reader.readAsText(file);
  };

  const handleImport = async () => {
    setImporting(true);
    setImportStatus(null);
    try {
      const parsed = JSON.parse(importText);
      if (!Array.isArray(parsed)) throw new Error('JSON payload must be an array of records');
      const res = await api.upsertRecords(token, importSource, parsed);
      setImportStatus({ ok: true, msg: `Validated and upserted ${res.upserted} ${importSource} record(s).` });
      onDataChanged();
      loadDiagnostics();
    } catch (err) {
      setImportStatus({ ok: false, msg: err instanceof Error ? err.message : 'Import failed' });
    } finally {
      setImporting(false);
    }
  };

  const handleSaveBook = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingBook(true);
    setBookStatus(null);
    try {
      const parsed = JSON.parse(bookJson);
      parsed.status = approved ? 'approved' : 'draft';
      parsed.verification_status = approved ? 'approved' : 'draft';
      await api.upsertRecords(token, 'playbooks', [parsed]);
      setBookStatus({ ok: true, msg: `Saved playbook ${parsed.playbook_id} (${parsed.status}).` });
      onDataChanged();
      loadDiagnostics();
    } catch (err) {
      setBookStatus({ ok: false, msg: err instanceof Error ? err.message : 'Failed to save playbook' });
    } finally {
      setSavingBook(false);
    }
  };

  const handleCreateGapDraft = async (draft: Record<string, unknown>) => {
    try {
      await api.upsertRecords(token, 'playbooks', [draft]);
      setSelectedBookId(String(draft.playbook_id));
      setBookJson(JSON.stringify(draft, null, 2));
      setApproved(false);
      setBookStatus({ ok: true, msg: `Draft ${draft.playbook_id} created with no invented actions. Review below before approving.` });
      onDataChanged();
      loadDiagnostics();
    } catch (err) {
      setBookStatus({ ok: false, msg: err instanceof Error ? err.message : 'Failed to create draft' });
    }
  };

  const handleTrain = async () => {
    setTraining(true);
    try {
      const model = await api.train(token);
      setTrainResult(model);
      loadDiagnostics();
    } finally {
      setTraining(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold tracking-tight flex items-center gap-2">
            <Settings2 className="w-5 h-5 text-brand-600 dark:text-sky-400" />
            <span>Admin Studio: Data, Playbooks &amp; Local Learning</span>
          </h2>
          <p className="text-xs text-slate-500">
            Team-scoped atomic record ingestion, human-reviewed playbook curation, link auditing, and offline feedback training.
          </p>
        </div>
        <button
          type="button"
          onClick={loadDiagnostics}
          disabled={loadingDiag}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loadingDiag ? 'animate-spin' : ''}`} />
          <span>Refresh Diagnostics</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Importer + Playbook Curation */}
        <div className="lg:col-span-7 space-y-5">
          {/* Batch JSON Importer */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 sm:p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
                <Upload className="w-4 h-4 text-brand-600 dark:text-sky-400" />
                <span>Atomic JSON Batch Upsert</span>
              </h3>
              <select
                value={importSource}
                onChange={(e) => setImportSource(e.target.value as 'cases' | 'bugs' | 'playbooks')}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 text-xs font-semibold"
              >
                <option value="cases">Destination: cases</option>
                <option value="bugs">Destination: bugs</option>
                <option value="playbooks">Destination: playbooks</option>
              </select>
            </div>

            <div className="flex items-center gap-3">
              <label className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800">
                <Upload className="w-3.5 h-3.5" />
                <span>Load .json file</span>
                <input type="file" accept=".json,application/json" onChange={handleFileUpload} className="hidden" />
              </label>
              <span className="text-[11px] text-slate-500">Or paste a JSON array below (matching IDs overwrite; others preserved)</span>
            </div>

            <textarea
              rows={5}
              value={importText}
              onChange={(e) => setImportText(e.target.value)}
              placeholder='[{"case_id": "CASE-9901", "status": "resolved", "product_version": "v4.2", "component": "gateway", "symptoms": "..."}]'
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-950 text-slate-100 p-3 font-mono text-xs"
            />

            {importStatus && (
              <div
                className={`flex items-start gap-2 rounded-lg border p-2.5 text-xs ${
                  importStatus.ok
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300'
                    : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300'
                }`}
              >
                {importStatus.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
                <span>{importStatus.msg}</span>
              </div>
            )}

            <button
              type="button"
              onClick={handleImport}
              disabled={importing || !importText.trim()}
              className="rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white px-4 py-2 text-xs font-semibold"
            >
              {importing ? 'Validating & Importing...' : 'Validate & Upsert Records'}
            </button>
          </div>

          {/* Playbook Editor */}
          <form
            onSubmit={handleSaveBook}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 sm:p-5 shadow-sm space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
                <BookOpen className="w-4 h-4 text-violet-600" />
                <span>Playbook Curation Editor</span>
              </h3>
              <select
                value={selectedBookId}
                onChange={(e) => handleSelectBook(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 text-xs font-mono"
              >
                <option value="NEW">+ New playbook</option>
                {(records?.playbooks || []).map((pb) => (
                  <option key={String(pb.playbook_id)} value={String(pb.playbook_id)}>
                    {String(pb.playbook_id)} — {String(pb.title || '').slice(0, 45)}
                  </option>
                ))}
              </select>
            </div>

            <textarea
              rows={11}
              value={bookJson}
              onChange={(e) => setBookJson(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-950 text-slate-100 p-3 font-mono text-xs"
            />

            <label className="flex items-center gap-2 text-xs font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={approved}
                onChange={(e) => setApproved(e.target.checked)}
                className="rounded text-brand-600"
              />
              <span>I reviewed the source evidence and approve this playbook (unchecked saves as draft)</span>
            </label>

            {bookStatus && (
              <div
                className={`flex items-start gap-2 rounded-lg border p-2.5 text-xs ${
                  bookStatus.ok
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300'
                    : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300'
                }`}
              >
                {bookStatus.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
                <span>{bookStatus.msg}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={savingBook}
              className="rounded-lg bg-slate-900 dark:bg-sky-600 hover:opacity-90 disabled:opacity-50 text-white px-4 py-2 text-xs font-semibold"
            >
              {savingBook ? 'Saving...' : 'Save Playbook'}
            </button>
          </form>
        </div>

        {/* Right: Learning + Knowledge Gaps + Broken Links + Config */}
        <div className="lg:col-span-5 space-y-5">
          {/* Local Feedback Learner */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
                <Brain className="w-4 h-4 text-indigo-500" />
                <span>Local Relevance Model</span>
              </h3>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                  trainResult?.ready
                    ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {trainResult?.ready ? 'Active' : 'Inactive'}
              </span>
            </div>

            {trainResult && (
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-xs space-y-1.5">
                {trainResult.reason && <p className="text-slate-600 dark:text-slate-300">{trainResult.reason}</p>}
                {trainResult.brier !== undefined && (
                  <div className="grid grid-cols-2 gap-2 font-mono">
                    <div>Held-out Brier: <strong>{trainResult.brier.toFixed(4)}</strong></div>
                    <div>Baseline Brier: <strong>{trainResult.baseline_brier?.toFixed(4)}</strong></div>
                  </div>
                )}
                {trainResult.weights && (
                  <div className="pt-2 space-y-1">
                    {Object.entries(trainResult.weights).map(([k, w]) => (
                      <div key={k} className="flex justify-between font-mono text-[11px]">
                        <span>{k}</span>
                        <span className="font-bold">{Number(w).toFixed(4)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={handleTrain}
              disabled={training}
              className="w-full rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white py-2 text-xs font-semibold"
            >
              {training ? 'Training & Evaluating...' : 'Train & Evaluate from Feedback'}
            </button>
          </div>

          {/* Knowledge Gap Clusters */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              Knowledge-Gap Clusters ({diag?.knowledge_gaps?.length ?? 0})
            </h3>
            {diag?.knowledge_gaps && diag.knowledge_gaps.length > 0 ? (
              <div className="space-y-2.5">
                {diag.knowledge_gaps.map((gap, i) => (
                  <div key={i} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-2">
                    <div className="font-bold">{gap.title}</div>
                    <ul className="list-disc list-inside text-slate-600 dark:text-slate-400">
                      {gap.examples.slice(0, 3).map((ex, idx) => (
                        <li key={idx} className="truncate">{ex}</li>
                      ))}
                    </ul>
                    <button
                      type="button"
                      onClick={() => handleCreateGapDraft(gap.draft)}
                      className="inline-flex items-center gap-1 rounded-md bg-violet-600 hover:bg-violet-700 text-white px-2.5 py-1 text-[11px] font-semibold"
                    >
                      <Plus className="w-3 h-3" />
                      <span>Create Draft Playbook</span>
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No knowledge-gap feedback clusters reported yet.</p>
            )}
          </div>

          {/* Broken Case Links */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-2.5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
              <Link2Off className="w-4 h-4 text-amber-500" />
              <span>Broken Case Link Audit ({diag?.broken_links?.length ?? 0})</span>
            </h3>
            {diag?.broken_links && diag.broken_links.length > 0 ? (
              <div className="max-h-40 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 text-xs">
                {diag.broken_links.map((bl, i) => (
                  <div key={i} className="py-1.5 flex items-center justify-between font-mono">
                    <button type="button" onClick={() => onInspectId(bl.record_id)} className="underline text-brand-600 dark:text-sky-400">
                      {bl.record_id}
                    </button>
                    <span className="text-rose-600">missing → {bl.missing_case}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-emerald-600 dark:text-emerald-400">All bug/playbook case references are valid.</p>
            )}
          </div>

          {/* Scoring Config */}
          {config && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-2.5">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
                <Sliders className="w-4 h-4 text-slate-500" />
                <span>Engine Configuration (config.json)</span>
              </h3>
              <div className="text-xs space-y-2">
                <div>
                  <div className="text-[11px] font-semibold text-slate-500 mb-1">Ranking Weights</div>
                  <div className="grid grid-cols-5 gap-1.5 font-mono text-[11px]">
                    {Object.entries(config.weights).map(([k, v]) => (
                      <div key={k} className="rounded bg-slate-50 dark:bg-slate-800 p-1.5 text-center">
                        <div className="text-slate-400 text-[10px]">{k}</div>
                        <div className="font-bold">{Math.round(v * 100)}%</div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="flex justify-between text-[11px] text-slate-500">
                  <span>Reference Date: <strong className="font-mono text-slate-700 dark:text-slate-200">{config.reference_date}</strong></span>
                  <span>Cache Size: <strong className="font-mono text-slate-700 dark:text-slate-200">{config.cache_size}</strong></span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
