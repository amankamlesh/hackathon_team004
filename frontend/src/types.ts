export type UserRole = 'admin' | 'viewer';

export interface AuthSession {
  team: string;
  role: UserRole;
  database: string;
}

export interface Claim {
  record_id: string;
  field: string;
  text: string;
}

export interface ComparisonRow {
  field: string;
  ticket: string | string[] | Record<string, string>;
  record: string | string[] | Record<string, string>;
}

export interface SourceCitation {
  id: string;
  type: 'case' | 'bug' | 'playbook' | string;
  version: string;
  status: string;
  date: string;
}

export interface ScoreBreakdown {
  version?: number;
  component?: number;
  keywords?: number;
  recency?: number;
  resolution?: number;
  tag?: number;
  [key: string]: number | undefined;
}

export interface PrecedentCard {
  title: string;
  record_id: string;
  item_type: 'case' | 'bug' | 'playbook' | string;
  category_label: 'Resolved Case' | 'Known Bug' | 'Playbook' | 'Active Case' | string;
  confidence: number;
  rank_score: number;
  score_breakdown: ScoreBreakdown;
  why_matched: string;
  key_differences: string[];
  next_steps: string[];
  source_citation: SourceCitation;
  verification_status: string;
  product_version?: string | null;
  component?: string | null;
  created_date?: string | null;
  novelty_warning: boolean;
  diagnostic_only: boolean;
  resolution_verified: boolean;
  verification_label: string;
  exact_error_match: boolean;
  exact_id_match: boolean;
  linked_id_match: boolean;
  detail_match: boolean;
  hybrid_score: number;
  claims: Claim[];
  extended_metadata: Record<string, unknown>;
  source_record: Record<string, unknown>;
  match_label: string;
  grounded: boolean;
  comparison: ComparisonRow[];
  concurrent_match?: boolean;
  learned_relevance?: number;
}

export interface ExtractedSignals {
  symptoms: string[];
  error_signatures: string[];
  environment: Record<string, string>;
  resource_state: Record<string, string>;
  absent_symptoms: string[];
  previous_version?: string | null;
  search_text?: string;
  product_version?: string | null;
  component?: string | null;
  recent_changes: string[];
  match_keywords: string[];
  owner?: string | null;
  team?: string | null;
  customer?: string | null;
  severity?: string | null;
  deployment_type?: string | null;
  tags: string[];
  root_cause_category?: string | null;
  symptom_type?: string | null;
}

export interface ConcurrentAlert {
  case_id: string;
  symptoms: string;
  version?: string | null;
  component?: string | null;
  opened?: string | null;
  shared_signals: string[];
  severity?: string | null;
  status?: string | null;
  owner: string;
  linked_bugs: Array<{ bug_id: string; status: string }>;
}

export interface IncidentCluster {
  component: string;
  version?: string | null;
  case_ids: string[];
}

export interface SlaStatus {
  case_id: string;
  hours_remaining: number;
  status: 'overdue' | 'due within 4 hours' | 'within deadline' | string;
}

export interface TriageInsights {
  suggested_severity: string;
  severity_reason: string;
  suggested_team: string;
  routing_basis: string;
  sla: SlaStatus[];
  sla_note: string;
  incident_clusters: IncidentCluster[];
}

export interface DuplicateLink {
  case_id: string;
  peer_id: string;
  note: string;
  actor: string;
  created: string;
}

export interface TriageResult {
  ai_search?: {
    status: 'grounded' | 'local_evidence' | 'lookup' | 'catalog' | 'not_configured' | 'insufficient_evidence' | 'unavailable';
    citations: Array<{ record_id: string; field: string; text: string }>;
    explanations?: Array<{
      record_id: string;
      confidence: number;
      verification: string;
      exact_error_match: boolean;
      context: ComparisonRow[];
      differences: string[];
      evidence: Array<Claim & { shared_terms: string[] }>;
    }>;
  };
  query: string;
  input_context: {
    version?: string | null;
    component?: string | null;
    signal_overrides?: SignalOverrides | null;
  };
  mode: 'lookup' | 'triage' | 'catalog';
  search_hits?: Array<{
    record_id: string;
    source: string;
    title: string;
    status: string;
    confidence?: number;
    symptoms?: string | string[];
    why_matched?: string[];
  }>;
  signals: ExtractedSignals;
  record_matches: Array<{ record_id: string; source: string; record: Record<string, unknown> }>;
  precedent_cards: PrecedentCard[];
  retrieval_summary: {
    total_candidates: number;
    resolved_cases: number;
    known_bugs: number;
    playbooks: number;
    open_cases: number;
  };
  active_cases: Array<Record<string, unknown>>;
  concurrent_incident_alerts: ConcurrentAlert[];
  novel_issue: boolean;
  insights: TriageInsights;
  timestamp: string;
  cache_hit?: boolean;
  duplicate_links?: DuplicateLink[];
  elapsed_ms?: number;
}

export interface SignalOverrides {
  symptoms?: string[];
  error_signatures?: string[];
  environment?: Record<string, string>;
  resource_state?: Record<string, string>;
  recent_changes?: string[];
}

export interface TriageFilters {
  owner?: string;
  customer?: string;
  severity?: string;
  environment?: string;
  deployment_type?: string;
  root_cause_category?: string;
  tag?: string;
}

export interface HistoryEntry {
  id: number;
  created: string;
  result: TriageResult;
}

export interface RecordFacets {
  components: string[];
  versions: string[];
  severities: string[];
  owners: string[];
  customers: string[];
  environments: string[];
  deployment_types: string[];
  root_cause_categories: string[];
  tags: string[];
  statuses: string[];
  verification_statuses: string[];
}

export interface RecordsResponse {
  cases: Array<Record<string, unknown>>;
  bugs: Array<Record<string, unknown>>;
  playbooks: Array<Record<string, unknown>>;
  facets: RecordFacets;
  counts: {
    cases: number;
    open_cases: number;
    bugs: number;
    playbooks: number;
  };
}

export interface InsightsOverview {
  active_cases: Array<Record<string, unknown>>;
  active_bugs: Array<Record<string, unknown>>;
  incident_clusters: IncidentCluster[];
  sla: SlaStatus[];
  sla_note: string;
  duplicate_links: DuplicateLink[];
  feedback_summary: {
    total: number;
    by_verdict: Record<string, number>;
  };
  counts: {
    cases: number;
    active_cases: number;
    bugs: number;
    active_bugs: number;
    playbooks: number;
  };
}

export interface DiagnosticsResponse {
  broken_links: Array<{ record_id: string; missing_case: string }>;
  knowledge_gaps: Array<{
    title: string;
    examples: string[];
    feedback_ids: number[];
    draft: Record<string, unknown>;
  }>;
  model: {
    ready: boolean;
    reason?: string;
    brier?: number;
    baseline_brier?: number;
    weights?: Record<string, number>;
    samples?: number;
    queries?: number;
  };
}

export interface EngineConfig {
  weights: Record<string, number>;
  decay_days: Record<string, number>;
  routes: Record<string, string>;
  cache_size: number;
  reference_date: string;
}
