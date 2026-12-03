import React from 'react';

export function ConfidenceBadge({ confidence }: { confidence: number }) {
  const tone =
    confidence >= 60
      ? 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800'
      : confidence >= 35
      ? 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800'
      : 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800';

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-bold tabular-nums ${tone}`}>
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          confidence >= 60 ? 'bg-emerald-500' : confidence >= 35 ? 'bg-amber-500' : 'bg-rose-500'
        }`}
      />
      {confidence}/100
    </span>
  );
}

export function VerificationBadge({ status, diagnosticOnly }: { status: string; diagnosticOnly?: boolean }) {
  const s = (status || 'unknown').toLowerCase();
  if (diagnosticOnly) {
    return (
      <span className="inline-flex items-center rounded-md border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
        Diagnostic only
      </span>
    );
  }
  const verified = ['confirmed', 'approved', 'verified'].includes(s);
  const active = ['active', 'in_progress', 'fix_in_progress', 'open'].includes(s);
  const tone = verified
    ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300'
    : active
    ? 'border-sky-200 bg-sky-50 text-sky-700 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-300'
    : 'border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300';

  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold capitalize ${tone}`}>
      {s.replace(/_/g, ' ')}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity?: string | null }) {
  if (!severity) return null;
  const s = severity.toUpperCase();
  const tone =
    s === 'S1'
      ? 'bg-rose-600 text-white'
      : s === 'S2'
      ? 'bg-amber-500 text-white'
      : s === 'S3'
      ? 'bg-sky-600 text-white'
      : 'bg-slate-500 text-white';
  return <span className={`inline-flex items-center rounded px-1.5 py-0.5 font-mono text-[11px] font-bold ${tone}`}>{s}</span>;
}

export function CategoryBadge({ category }: { category: string }) {
  const tone =
    category === 'Resolved Case'
      ? 'bg-teal-50 text-teal-800 border-teal-200 dark:bg-teal-950/50 dark:text-teal-300 dark:border-teal-800'
      : category === 'Known Bug'
      ? 'bg-indigo-50 text-indigo-800 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800'
      : category === 'Playbook'
      ? 'bg-violet-50 text-violet-800 border-violet-200 dark:bg-violet-950/50 dark:text-violet-300 dark:border-violet-800'
      : 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800';

  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold ${tone}`}>
      {category}
    </span>
  );
}
