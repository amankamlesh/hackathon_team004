import React, { useState, useEffect } from 'react';
import { CheckCircle2, MessageSquarePlus, AlertCircle } from 'lucide-react';
import type { PrecedentCard, TriageResult } from '../types';
import { api } from '../api';

interface FeedbackPanelProps {
  token: string;
  result: TriageResult;
  selectedRecordId: string;
  onChangeRecordId: (id: string) => void;
  checkedStepsByCard: Record<string, string[]>;
  onSaved: () => void;
}

export function FeedbackPanel({
  token,
  result,
  selectedRecordId,
  onChangeRecordId,
  checkedStepsByCard,
  onSaved,
}: FeedbackPanelProps) {
  const [verdict, setVerdict] = useState<'helpful' | 'not_helpful' | 'knowledge_gap' | 'confirmed_fix'>('helpful');
  const [resolutionNote, setResolutionNote] = useState('');
  const [appliedSteps, setAppliedSteps] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const cards = result.precedent_cards || [];
  const selectedCard: PrecedentCard | undefined = cards.find((c) => c.record_id === selectedRecordId);

  useEffect(() => {
    setSaved(false);
    setError(null);
  }, [result.timestamp, result.query]);

  useEffect(() => {
    if (selectedRecordId && checkedStepsByCard[selectedRecordId]) {
      setAppliedSteps(checkedStepsByCard[selectedRecordId]);
    } else {
      setAppliedSteps([]);
    }
  }, [selectedRecordId, checkedStepsByCard]);

  const toggleStep = (step: string) => {
    setAppliedSteps((prev) => (prev.includes(step) ? prev.filter((s) => s !== step) : [...prev, step]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.feedback(token, {
        query: result.query,
        verdict,
        record_id: selectedRecordId === 'NONE' ? null : selectedRecordId,
        version: result.input_context?.version ?? null,
        component: result.input_context?.component ?? null,
        signal_overrides: result.input_context?.signal_overrides ?? null,
        resolution_note: resolutionNote,
        applied_steps: verdict === 'confirmed_fix' ? appliedSteps : [],
      });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save feedback');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm space-y-3"
    >
      <div className="flex items-center gap-2">
        <MessageSquarePlus className="w-4 h-4 text-brand-600 dark:text-sky-400" />
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
          TSR Grounded Feedback
        </h3>
      </div>

      <div>
        <label className="block text-[11px] font-semibold text-slate-500 mb-1">Record to review</label>
        <select
          value={selectedRecordId}
          onChange={(e) => onChangeRecordId(e.target.value)}
          className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-2 text-xs font-medium"
        >
          <option value="NONE">No specific record (query-level)</option>
          {cards.map((c) => (
            <option key={c.record_id} value={c.record_id}>
              {c.record_id} — {c.category_label} ({c.confidence}/100)
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-[11px] font-semibold text-slate-500 mb-1.5">Verdict</label>
        <div className="grid grid-cols-2 gap-1.5">
          {[
            { id: 'helpful', label: 'Helpful' },
            { id: 'not_helpful', label: 'Not Helpful' },
            { id: 'knowledge_gap', label: 'Knowledge Gap' },
            { id: 'confirmed_fix', label: 'Confirmed Fix' },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setVerdict(opt.id as typeof verdict)}
              className={`rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                verdict === opt.id
                  ? 'border-brand-600 bg-brand-600 text-white'
                  : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {verdict === 'confirmed_fix' && (
        <div className="space-y-2.5 pt-1 border-t border-slate-100 dark:border-slate-800">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Documented actions applied (required)
            </label>
            {selectedCard && selectedCard.next_steps.length > 0 ? (
              <div className="space-y-1 max-h-36 overflow-y-auto">
                {selectedCard.next_steps.map((step) => (
                  <label key={step} className="flex items-start gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={appliedSteps.includes(step)}
                      onChange={() => toggleStep(step)}
                      className="mt-0.5 rounded text-teal-600"
                    />
                    <span>{step}</span>
                  </label>
                ))}
              </div>
            ) : (
              <p className="text-xs text-amber-600">Select a record with documented actions to confirm a fix.</p>
            )}
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Observed resolution note</label>
            <textarea
              rows={2}
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              placeholder="Describe how the documented steps resolved the issue..."
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
            />
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-1.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 p-2 text-xs text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {saved ? (
        <div className="flex items-center gap-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 p-2.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
          <CheckCircle2 className="w-4 h-4" />
          <span>Feedback saved to local team database.</span>
        </div>
      ) : (
        <button
          type="submit"
          disabled={saving}
          className="w-full rounded-lg bg-slate-900 dark:bg-sky-600 hover:opacity-90 disabled:opacity-50 text-white py-2 text-xs font-semibold"
        >
          {saving ? 'Saving...' : 'Save Feedback'}
        </button>
      )}
    </form>
  );
}
