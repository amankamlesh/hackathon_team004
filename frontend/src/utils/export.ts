import type { TriageResult } from '../types';

export function buildGroundedReportText(result: TriageResult): string {
  const lines: string[] = [
    'Case Intelligence report',
    `Query: ${result.query || ''}`,
    `Mode: ${result.mode} | Timestamp: ${result.timestamp}`,
    '',
  ];
  if (result.novel_issue && result.mode !== 'lookup') {
    lines.push('WARNING: Novel-issue guardrail active — no strong verified precedent found.');
    lines.push('');
  }
  for (const card of result.precedent_cards || []) {
    lines.push(`[${card.record_id}] ${card.category_label} — ${card.match_label}`);
    for (const claim of card.claims || []) {
      lines.push(`${claim.field}: ${claim.text} [${claim.record_id}]`);
    }
    for (const diff of card.key_differences || []) {
      lines.push(diff);
    }
    lines.push('');
  }
  return lines.join('\n');
}

export function buildEmailDraft(result: TriageResult): string {
  const body = buildGroundedReportText(result);
  return [
    'Subject: Case Intelligence report',
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset="utf-8"',
    '',
    body,
  ].join('\r\n');
}

export function downloadBlob(filename: string, content: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}
