import React, { useState } from 'react';
import { X, Search, Copy, Check, ExternalLink } from 'lucide-react';
import { SeverityBadge, VerificationBadge } from './Badge';

interface RecordDrawerProps {
  record: { source: string; data: Record<string, unknown> } | null;
  onClose: () => void;
  onRunLookup: (recordId: string) => void;
  onInspectId: (recordId: string) => void;
}

export function RecordDrawer({ record, onClose, onRunLookup, onInspectId }: RecordDrawerProps) {
  const [copied, setCopied] = useState(false);

  if (!record) return null;
  const data = record.data;
  const id = String(data.case_id || data.bug_id || data.playbook_id || data.id || 'UNKNOWN');

  const handleCopy = () => {
    navigator.clipboard.writeText(JSON.stringify(data, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const linkFields = ['affected_cases', 'applicable_cases', 'linked_bugs', 'linked_playbooks', 'related_cases'];
  const listSteps = (data.resolution_steps || data.actions) as string[] | undefined;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-[1px]">
      <div className="w-full max-w-2xl bg-white dark:bg-slate-900 h-full shadow-2xl border-l border-slate-200 dark:border-slate-800 flex flex-col">
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 flex-wrap">
            <span className="font-mono text-lg font-bold text-brand-600 dark:text-sky-300">{id}</span>
            <span className="text-xs uppercase tracking-wider font-semibold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {record.source.replace(/s$/, '')}
            </span>
            <SeverityBadge severity={data.severity as string | undefined} />
            <VerificationBadge
              status={String(data.verification_status || data.status || 'unknown')}
              diagnosticOnly={record.source === 'playbooks' && data.purpose === 'diagnostic'}
            />
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close drawer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5 text-sm">
          {Boolean(data.title || data.summary) && (
            <div className="space-y-1">
              {Boolean(data.title) && <h3 className="font-bold text-base">{String(data.title)}</h3>}
              {Boolean(data.summary) && <p className="text-slate-600 dark:text-slate-300">{String(data.summary)}</p>}
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {[
              ['Version', data.product_version],
              ['Component', data.component],
              ['Status', data.status],
              ['Owner', data.owner],
              ['Customer', data.customer],
              ['Created', data.created_date],
              ['Environment', typeof data.environment === 'object' ? JSON.stringify(data.environment) : data.environment],
              ['Deployment', data.deployment_type],
              ['Fix Version', data.fix_version],
            ]
              .filter(([, val]) => val !== undefined && val !== null && val !== '')
              .map(([label, val]) => (
                <div key={String(label)} className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 p-2.5">
                  <div className="text-[11px] font-semibold uppercase text-slate-500 dark:text-slate-400">{String(label)}</div>
                  <div className="font-medium text-slate-800 dark:text-slate-200 truncate" title={String(val)}>
                    {String(val)}
                  </div>
                </div>
              ))}
          </div>

          {Boolean(data.symptoms) && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Symptoms</h4>
              <p className="rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 p-3">
                {String(data.symptoms)}
              </p>
            </div>
          )}

          {Boolean(data.error_signature) && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Error Signature</h4>
              <code className="block rounded-lg bg-slate-900 text-amber-300 p-3 font-mono text-xs">
                {String(data.error_signature)}
              </code>
            </div>
          )}

          {Boolean(data.root_cause) && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Documented Root Cause</h4>
              <p className="rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 p-3">
                {String(data.root_cause)}
              </p>
            </div>
          )}

          {Array.isArray(listSteps) && listSteps.length > 0 && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1.5">
                {record.source === 'playbooks' ? 'Playbook Actions' : 'Documented Resolution Steps'}
              </h4>
              <ol className="space-y-1.5 list-decimal list-inside rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 p-3">
                {listSteps.map((step, i) => (
                  <li key={i} className="text-slate-700 dark:text-slate-200">
                    {step}
                  </li>
                ))}
              </ol>
            </div>
          )}

          {linkFields.some((f) => Array.isArray(data[f]) && (data[f] as unknown[]).length > 0) && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1.5">Linked Records</h4>
              <div className="flex flex-wrap gap-2">
                {linkFields.flatMap((f) =>
                  Array.isArray(data[f])
                    ? (data[f] as string[]).map((linkedId) => (
                        <button
                          key={`${f}-${linkedId}`}
                          onClick={() => onInspectId(linkedId)}
                          className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 dark:border-sky-800 dark:bg-sky-950/60 px-2.5 py-1 font-mono text-xs font-semibold text-brand-700 dark:text-sky-300 hover:opacity-80"
                        >
                          <span>{linkedId}</span>
                          <ExternalLink className="w-3 h-3" />
                        </button>
                      ))
                    : []
                )}
              </div>
            </div>
          )}

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">Raw Source JSON</h4>
              <button
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 dark:text-slate-300 hover:text-brand-600"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? 'Copied' : 'Copy JSON'}</span>
              </button>
            </div>
            <pre className="rounded-lg bg-slate-900 text-slate-100 p-3.5 font-mono text-xs overflow-x-auto max-h-72">
              {JSON.stringify(data, null, 2)}
            </pre>
          </div>
        </div>

        <div className="px-6 py-3.5 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-900/80">
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-300 dark:border-slate-700 px-3.5 py-2 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Close
          </button>
          <button
            onClick={() => {
              onRunLookup(id);
              onClose();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-xs font-semibold"
          >
            <Search className="w-3.5 h-3.5" />
            <span>Triage / Lookup {id}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
