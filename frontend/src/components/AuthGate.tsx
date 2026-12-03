import React, { useState } from 'react';
import { KeyRound, ShieldCheck, AlertCircle, Terminal } from 'lucide-react';

interface AuthGateProps {
  error: string | null;
  loading: boolean;
  onAuthenticate: (token: string) => void;
  defaultDevToken?: string;
}

export function AuthGate({ error, loading, onAuthenticate, defaultDevToken }: AuthGateProps) {
  const [token, setToken] = useState(defaultDevToken || '');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (token.trim()) {
      onAuthenticate(token.trim());
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xl p-7">
        <div className="flex items-center gap-3 mb-5">
          <div className="h-11 w-11 rounded-xl bg-brand-600 text-white flex items-center justify-center shadow-sm">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Case Intelligence</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">Team-scoped support triage workspace</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Access Token
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste your Bearer access token..."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 pl-9 pr-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                autoFocus
              />
            </div>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 dark:border-rose-900 dark:bg-rose-950/50 p-3 text-xs text-rose-700 dark:text-rose-300">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !token.trim()}
            className="w-full rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-semibold py-2.5 text-sm transition"
          >
            {loading ? 'Verifying token...' : 'Connect to Workspace'}
          </button>
        </form>

        <div className="mt-6 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 p-3.5 text-xs text-slate-600 dark:text-slate-400 space-y-1.5">
          <div className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-300">
            <Terminal className="w-3.5 h-3.5" />
            <span>API Authentication</span>
          </div>
          <p>
            Tokens map to team &amp; role via <code className="font-mono text-[11px] bg-slate-200/70 dark:bg-slate-700 px-1 rounded">TRIAGE_API_KEYS</code>.
            Run <code className="font-mono text-[11px] bg-slate-200/70 dark:bg-slate-700 px-1 rounded">.\scripts\start_react.ps1</code> to launch with local demo credentials.
          </p>
        </div>
      </div>
    </div>
  );
}
