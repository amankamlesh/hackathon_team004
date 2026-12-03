import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Database,
  History,
  LogOut,
  Menu,
  Moon,
  Radar,
  Search,
  Settings2,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react';
import { api, ApiError } from './api';
import type {
  AuthSession,
  EngineConfig,
  HistoryEntry,
  InsightsOverview,
  RecordsResponse,
  SignalOverrides,
  TriageFilters,
  TriageResult,
} from './types';
import { AuthGate } from './components/AuthGate';
import { TriageView } from './components/TriageView';
import { IncidentRadarView } from './components/IncidentRadarView';
import { KnowledgeExplorerView } from './components/KnowledgeExplorerView';
import { AdminStudioView } from './components/AdminStudioView';
import { RecordDrawer } from './components/RecordDrawer';

type NavTab = 'triage' | 'radar' | 'explorer' | 'admin';

const TOKEN_STORAGE_KEY = 'ci_workspace_token';
const DEV_DEFAULT_TOKEN = import.meta.env.VITE_DEV_TOKEN || '';

export function App() {
  const [token, setToken] = useState<string>(() => localStorage.getItem(TOKEN_STORAGE_KEY) || DEV_DEFAULT_TOKEN);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(Boolean(token));

  const [dark, setDark] = useState<boolean>(() => localStorage.getItem('ci_theme') === 'dark');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<NavTab>('triage');
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);

  // Live workspace data
  const [records, setRecords] = useState<RecordsResponse | null>(null);
  const [overview, setOverview] = useState<InsightsOverview | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [config, setConfig] = useState<EngineConfig | null>(null);
  const [loadingWorkspace, setLoadingWorkspace] = useState(false);

  // Triage console state
  const [query, setQuery] = useState('');
  const [version, setVersion] = useState('');
  const [component, setComponent] = useState('');
  const [filters, setFilters] = useState<TriageFilters>({});
  const [triageResult, setTriageResult] = useState<TriageResult | null>(null);
  const [triageLoading, setTriageLoading] = useState(false);
  const [triageError, setTriageError] = useState<string | null>(null);

  // Record drill-down drawer & quick duplicate linking
  const [drawerRecord, setDrawerRecord] = useState<{ source: string; data: Record<string, unknown> } | null>(null);
  const [radarPrefillCase, setRadarPrefillCase] = useState<string | undefined>(undefined);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('ci_theme', dark ? 'dark' : 'light');
  }, [dark]);

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setApiHealthy(h.status === 'UP');
    } catch {
      setApiHealthy(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
    const timer = setInterval(checkHealth, 30000);
    return () => clearInterval(timer);
  }, [checkHealth]);

  const loadWorkspace = useCallback(async (activeToken: string) => {
    setLoadingWorkspace(true);
    try {
      const [recs, ov, hist, cfg] = await Promise.all([
        api.records(activeToken),
        api.insightsOverview(activeToken),
        api.history(activeToken),
        api.config(activeToken),
      ]);
      setRecords(recs);
      setOverview(ov);
      setHistory(hist);
      setConfig(cfg);
    } finally {
      setLoadingWorkspace(false);
    }
  }, []);

  const connectToken = useCallback(
    async (candidateToken: string) => {
      setAuthLoading(true);
      setAuthError(null);
      try {
        const me = await api.authMe(candidateToken);
        setToken(candidateToken);
        localStorage.setItem(TOKEN_STORAGE_KEY, candidateToken);
        setSession(me);
        await loadWorkspace(candidateToken);
      } catch (err) {
        setSession(null);
        if (err instanceof ApiError && err.status === 401) {
          setAuthError('Invalid or missing access token.');
        } else {
          setAuthError(err instanceof Error ? err.message : 'Unable to reach API backend.');
        }
      } finally {
        setAuthLoading(false);
      }
    },
    [loadWorkspace]
  );

  useEffect(() => {
    if (token) {
      connectToken(token);
    }
  }, []);

  const handleSignOut = () => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken('');
    setSession(null);
    setTriageResult(null);
    setRecords(null);
    setOverview(null);
    setHistory([]);
  };

  const runTriage = async (overrideQuery?: string, signalOverrides?: SignalOverrides | null, aiSearch = false) => {
    const q = (overrideQuery ?? query).trim();
    if (!q || !token) return;
    setTriageLoading(true);
    setTriageError(null);
    try {
      const res = await api.triage(token, {
        problem_description: q,
        version: version.trim() || null,
        component: component.trim() || null,
        signal_overrides: signalOverrides ?? null,
        ai_search: aiSearch,
        filters,
      });
      setTriageResult(res);
      setActiveTab('triage');
      const hist = await api.history(token);
      setHistory(hist);
    } catch (err) {
      setTriageError(err instanceof Error ? err.message : 'Triage query failed');
    } finally {
      setTriageLoading(false);
    }
  };

  const inspectRecordById = async (recordId: string) => {
    if (!records) {
      runTriage(recordId);
      return;
    }
    const foundCase = records.cases.find((c) => c.case_id === recordId);
    if (foundCase) {
      setDrawerRecord({ source: 'cases', data: foundCase });
      return;
    }
    const foundBug = records.bugs.find((b) => b.bug_id === recordId);
    if (foundBug) {
      setDrawerRecord({ source: 'bugs', data: foundBug });
      return;
    }
    const foundBook = records.playbooks.find((p) => p.playbook_id === recordId);
    if (foundBook) {
      setDrawerRecord({ source: 'playbooks', data: foundBook });
      return;
    }
    // Fallback to lookup search if not in cache
    setQuery(recordId);
    runTriage(recordId);
  };

  if (!session) {
    return (
      <AuthGate
        error={authError}
        loading={authLoading}
        onAuthenticate={connectToken}
        defaultDevToken={DEV_DEFAULT_TOKEN}
      />
    );
  }

  const navItems: Array<{ id: NavTab; label: string; icon: React.ComponentType<{ className?: string }>; badge?: number }> = [
    { id: 'triage', label: 'Triage Console', icon: Search },
    {
      id: 'radar',
      label: 'Incident Radar',
      icon: Radar,
      badge: overview?.counts.active_cases,
    },
    {
      id: 'explorer',
      label: 'Knowledge Explorer',
      icon: Database,
      badge: records ? records.counts.cases + records.counts.bugs + records.counts.playbooks : undefined,
    },
  ];
  if (session.role === 'admin') {
    navItems.push({ id: 'admin', label: 'Admin Studio', icon: Settings2 });
  }

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Workspace Rail */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-72 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-brand-600 text-white flex items-center justify-center shadow-sm">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-sm leading-tight">Case Intelligence</div>
              <div className="text-[11px] text-slate-500">Precedent Finder</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 rounded text-slate-500"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Team & Connection Info */}
        <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-800/80 text-xs space-y-1.5 bg-slate-50/70 dark:bg-slate-950/30">
          <div className="flex items-center justify-between">
            <span className="text-slate-500">Team / Role</span>
            <span className="font-mono font-bold text-brand-700 dark:text-sky-300">
              {session.team} · {session.role}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-500">API Status</span>
            <span className="inline-flex items-center gap-1 font-semibold">
              <Activity className={`w-3 h-3 ${apiHealthy ? 'text-emerald-500' : 'text-rose-500'}`} />
              <span>{apiHealthy ? 'Connected' : 'Offline'}</span>
            </span>
          </div>
        </div>

        {/* Navigation */}
        <nav className="p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveTab(item.id);
                  setSidebarOpen(false);
                }}
                className={`w-full flex items-center justify-between rounded-xl px-3 py-2.5 text-xs font-semibold transition ${
                  active
                    ? 'bg-brand-600 text-white shadow-sm'
                    : 'text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="w-4 h-4" />
                  <span>{item.label}</span>
                </span>
                {item.badge !== undefined && (
                  <span
                    className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                      active ? 'bg-white/20 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Recent History */}
        <div className="flex-1 overflow-y-auto px-3 py-2 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-1.5 px-2 py-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-400">
            <History className="w-3.5 h-3.5" />
            <span>Recent Team Queries</span>
          </div>
          {history.length > 0 ? (
            <div className="space-y-1">
              {history.slice(0, 15).map((h) => (
                <button
                  key={h.id}
                  type="button"
                  onClick={() => {
                    setQuery(h.result.query || '');
                    setVersion(h.result.input_context?.version || '');
                    setComponent(h.result.input_context?.component || '');
                    setTriageResult(h.result);
                    setActiveTab('triage');
                    setSidebarOpen(false);
                  }}
                  className="w-full text-left rounded-lg px-2.5 py-2 text-xs hover:bg-slate-100 dark:hover:bg-slate-800 transition group"
                >
                  <div className="font-medium text-slate-700 dark:text-slate-200 truncate group-hover:text-brand-600">
                    {h.result.query}
                  </div>
                  <div className="text-[10px] text-slate-400 flex justify-between mt-0.5">
                    <span>{h.result.mode}</span>
                    <span>{h.result.precedent_cards?.length ?? 0} cards</span>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <p className="px-2 text-xs text-slate-400">No queries recorded yet.</p>
          )}
        </div>

        {/* Footer */}
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setDark(!dark)}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1.5 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {dark ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5" />}
            <span>{dark ? 'Light' : 'Dark'}</span>
          </button>
          <button
            type="button"
            onClick={handleSignOut}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-slate-700 px-2.5 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30"
            title="Disconnect / switch token"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Switch</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 bg-white/85 dark:bg-slate-900/85 backdrop-blur border-b border-slate-200 dark:border-slate-800 px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-base sm:text-lg font-extrabold tracking-tight">
                {activeTab === 'triage' && 'Triage & Precedent Finder'}
                {activeTab === 'radar' && 'Incident Radar'}
                {activeTab === 'explorer' && 'Knowledge Explorer'}
                {activeTab === 'admin' && 'Admin Studio'}
              </h1>
              <p className="text-[11px] text-slate-500 hidden sm:block">
                Search precedent, diagnose impact, and cite verified source evidence
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/50 px-3 py-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Local Grounded Engine
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          {activeTab === 'triage' && (
            <TriageView
              token={token}
              query={query}
              onChangeQuery={setQuery}
              version={version}
              onChangeVersion={setVersion}
              component={component}
              onChangeComponent={setComponent}
              filters={filters}
              onChangeFilters={setFilters}
              facets={records?.facets || null}
              result={triageResult}
              loading={triageLoading}
              error={triageError}
              onSubmitSearch={runTriage}
              onInspectId={inspectRecordById}
              onQuickLinkDuplicate={(caseId) => {
                setRadarPrefillCase(caseId);
                setActiveTab('radar');
              }}
              onFeedbackSaved={() => loadWorkspace(token)}
            />
          )}

          {activeTab === 'radar' && (
            <IncidentRadarView
              token={token}
              overview={overview}
              loading={loadingWorkspace}
              onRefresh={() => loadWorkspace(token)}
              onInspectId={inspectRecordById}
              initialCaseId={radarPrefillCase}
            />
          )}

          {activeTab === 'explorer' && (
            <KnowledgeExplorerView
              records={records}
              loading={loadingWorkspace}
              onInspectRecord={(source, data) => setDrawerRecord({ source, data })}
              onTriageId={(id) => {
                setQuery(id);
                runTriage(id);
              }}
            />
          )}

          {activeTab === 'admin' && session.role === 'admin' && (
            <AdminStudioView
              token={token}
              records={records}
              config={config}
              onDataChanged={() => loadWorkspace(token)}
              onInspectId={inspectRecordById}
            />
          )}
        </main>
      </div>

      {/* Record Drill-down Drawer */}
      <RecordDrawer
        record={drawerRecord}
        onClose={() => setDrawerRecord(null)}
        onRunLookup={(id) => {
          setQuery(id);
          runTriage(id);
        }}
        onInspectId={inspectRecordById}
      />
    </div>
  );
}

export default App;
