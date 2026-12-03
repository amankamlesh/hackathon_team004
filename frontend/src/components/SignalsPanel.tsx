import React, { useState, useEffect } from 'react';
import { Cpu, SlidersHorizontal, Plus, X, RotateCcw } from 'lucide-react';
import type { ExtractedSignals, SignalOverrides } from '../types';

interface SignalsPanelProps {
  signals: ExtractedSignals;
  activeOverrides: SignalOverrides | null | undefined;
  onApplyOverrides: (overrides: SignalOverrides | null) => void;
  loading: boolean;
}

export function SignalsPanel({ signals, activeOverrides, onApplyOverrides, loading }: SignalsPanelProps) {
  const [editing, setEditing] = useState(false);
  const [symptoms, setSymptoms] = useState<string[]>(signals.symptoms || []);
  const [errors, setErrors] = useState<string[]>(signals.error_signatures || []);
  const [newSymptom, setNewSymptom] = useState('');
  const [newError, setNewError] = useState('');

  useEffect(() => {
    setSymptoms(signals.symptoms || []);
    setErrors(signals.error_signatures || []);
  }, [signals]);

  const addSymptom = () => {
    const val = newSymptom.trim();
    if (val && !symptoms.includes(val)) {
      setSymptoms([...symptoms, val]);
      setNewSymptom('');
    }
  };

  const addError = () => {
    const val = newError.trim().toUpperCase();
    if (val && !errors.includes(val)) {
      setErrors([...errors, val]);
      setNewError('');
    }
  };

  const handleApply = () => {
    onApplyOverrides({
      symptoms,
      error_signatures: errors,
    });
    setEditing(false);
  };

  const handleReset = () => {
    onApplyOverrides(null);
    setEditing(false);
  };

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <Cpu className="w-4 h-4 text-brand-600 dark:text-sky-400" />
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Stage 1 Extracted Signals
          </h3>
          {activeOverrides && (
            <span className="rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 px-2 py-0.5 text-[10px] font-bold">
              Overrides active
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {activeOverrides && (
            <button
              type="button"
              onClick={handleReset}
              disabled={loading}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            >
              <RotateCcw className="w-3 h-3" />
              <span>Reset</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setEditing(!editing)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <SlidersHorizontal className="w-3 h-3" />
            <span>{editing ? 'Cancel' : 'Tune Signals'}</span>
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 text-xs">
        <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 px-2.5 py-1.5">
          <span className="text-slate-500 mr-1.5">Version:</span>
          <span className="font-mono font-semibold">{signals.product_version || 'auto/none'}</span>
        </div>
        <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 px-2.5 py-1.5">
          <span className="text-slate-500 mr-1.5">Component:</span>
          <span className="font-mono font-semibold">{signals.component || 'auto/none'}</span>
        </div>
        {signals.symptom_type && (
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 px-2.5 py-1.5">
            <span className="text-slate-500 mr-1.5">Symptom Class:</span>
            <span className="font-semibold capitalize">{signals.symptom_type}</span>
          </div>
        )}
        {signals.root_cause_category && (
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 px-2.5 py-1.5">
            <span className="text-slate-500 mr-1.5">Category Hint:</span>
            <span className="font-semibold">{signals.root_cause_category}</span>
          </div>
        )}
        {Object.entries(signals.environment || {}).map(([k, v]) => (
          <div key={k} className="rounded-lg bg-sky-50 dark:bg-sky-950/50 border border-sky-200 dark:border-sky-800 px-2.5 py-1.5">
            <span className="text-sky-600 dark:text-sky-400 mr-1">{k}:</span>
            <span className="font-mono font-semibold">{v}</span>
          </div>
        ))}
        {Object.entries(signals.resource_state || {}).map(([k, v]) => (
          <div key={k} className="rounded-lg bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 px-2.5 py-1.5">
            <span className="text-emerald-700 dark:text-emerald-400 mr-1">{k}:</span>
            <span className="font-mono font-semibold">{v}</span>
          </div>
        ))}
      </div>

      {(signals.symptoms?.length > 0 || signals.error_signatures?.length > 0 || signals.match_keywords?.length > 0) && (
        <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center gap-1.5 text-xs">
          {signals.symptoms?.map((s) => (
            <span key={s} className="rounded-full bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 px-2.5 py-0.5 font-medium">
              symptom: {s}
            </span>
          ))}
          {signals.error_signatures?.map((err) => (
            <span key={err} className="rounded-full bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300 px-2.5 py-0.5 font-mono font-semibold">
              {err}
            </span>
          ))}
          {signals.absent_symptoms?.map((ab) => (
            <span key={ab} className="rounded-full bg-slate-100 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-slate-500 line-through px-2.5 py-0.5">
              {ab}
            </span>
          ))}
          {signals.match_keywords?.slice(0, 10).map((kw) => (
            <span key={kw} className="rounded-md bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 px-2 py-0.5 font-mono text-[11px]">
              #{kw}
            </span>
          ))}
        </div>
      )}

      {editing && (
        <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-800 space-y-3 bg-slate-50 dark:bg-slate-800/40 rounded-lg p-3">
          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">Override Symptoms</label>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {symptoms.map((s) => (
                <span key={s} className="inline-flex items-center gap-1 rounded-full bg-amber-100 dark:bg-amber-900/50 text-amber-900 dark:text-amber-200 px-2.5 py-0.5 text-xs">
                  {s}
                  <button type="button" onClick={() => setSymptoms(symptoms.filter((item) => item !== s))}>
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={newSymptom}
                onChange={(e) => setNewSymptom(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addSymptom())}
                placeholder="Add symptom (e.g. deadlock, timeout)..."
                className="flex-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs"
              />
              <button type="button" onClick={addSymptom} className="inline-flex items-center gap-1 rounded-md bg-slate-200 dark:bg-slate-700 px-2.5 py-1 text-xs font-semibold">
                <Plus className="w-3 h-3" /> Add
              </button>
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">Override Error Signatures</label>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {errors.map((err) => (
                <span key={err} className="inline-flex items-center gap-1 rounded-full bg-rose-100 dark:bg-rose-900/50 text-rose-900 dark:text-rose-200 px-2.5 py-0.5 text-xs font-mono">
                  {err}
                  <button type="button" onClick={() => setErrors(errors.filter((item) => item !== err))}>
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={newError}
                onChange={(e) => setNewError(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addError())}
                placeholder="Add error signature (e.g. ERR-GATEWAY-502)..."
                className="flex-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-mono"
              />
              <button type="button" onClick={addError} className="inline-flex items-center gap-1 rounded-md bg-slate-200 dark:bg-slate-700 px-2.5 py-1 text-xs font-semibold">
                <Plus className="w-3 h-3" /> Add
              </button>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleApply}
              disabled={loading}
              className="rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-3.5 py-1.5 text-xs font-semibold"
            >
              Re-run Triage with Overrides
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
