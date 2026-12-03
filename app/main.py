"""One local assistant for IDs, record details and customer problem triage."""
import json
import os
import sys
from pathlib import Path
from email.message import EmailMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import streamlit as st
from runtime import Runtime, authenticate
from grounding import report_text

st.set_page_config(page_title='Case Intelligence Assistant', page_icon='CI', layout='wide', initial_sidebar_state='expanded')

st.markdown("""
<style>
:root {
  --ink: #17212f;
  --muted: #687386;
  --line: #dde3ea;
  --panel: #ffffff;
  --canvas: #f4f6f8;
  --navy: #183b56;
  --teal: #147d64;
  --amber: #a66a12;
  --red: #b64a4a;
}
html, body, [class*="css"] { font-family: "Aptos", "Segoe UI", sans-serif; }
.stApp { background: var(--canvas); color: var(--ink); }
section[data-testid="stSidebar"] { background: #eef2f5; border-right: 1px solid var(--line); }
section[data-testid="stSidebar"] > div { padding-top: 1.25rem; }
.block-container { max-width: 1180px; padding-top: 1.5rem; padding-bottom: 3rem; }
[data-testid="stHeader"] { background: transparent; }
.app-header { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 14px; }
.app-title { font-size: 25px; line-height: 1.15; font-weight: 750; letter-spacing: 0; }
.app-subtitle { color: var(--muted); margin-top: 5px; font-size: 14px; }
.status-chip { border: 1px solid #bdd6cc; background: #edf7f3; color: #216653; border-radius: 999px; padding: 7px 11px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.search-panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 18px; margin-bottom: 16px; box-shadow: 0 2px 10px rgba(23,33,47,.04); }
.search-panel textarea { border-radius: 6px !important; }
.context-grid div[data-testid="stForm"] { border: 0; padding: 0; }
.metric-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 12px 0 16px; }
.metric-card { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; min-height: 72px; }
.metric-label { color: var(--muted); font-size: 12px; font-weight: 700; text-transform: uppercase; }
.metric-value { color: var(--ink); font-size: 20px; font-weight: 760; margin-top: 5px; }
.record-card { background: var(--panel); border: 1px solid var(--line); border-left: 4px solid var(--teal); border-radius: 8px; padding: 16px; margin-bottom: 10px; }
.record-card.alert { border-left-color: var(--amber); }
.record-head { display: flex; justify-content: space-between; gap: 12px; align-items: start; }
.record-id { font-size: 16px; font-weight: 800; }
.record-meta { color: var(--muted); font-size: 12px; margin-top: 5px; }
.score-badge { border-radius: 999px; background: #edf1f4; color: var(--navy); padding: 6px 9px; font-size: 12px; font-weight: 800; white-space: nowrap; }
.soft-panel { background: #f8fafb; border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; }
[data-testid="stContainer"] { border-radius: 8px; }
button[kind="primary"] { background: var(--navy) !important; border: 1px solid var(--navy) !important; border-radius: 6px !important; }
button[kind="secondary"] { border-radius: 6px !important; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
@media (max-width: 700px) {
  .block-container { padding: 1rem .75rem 2rem; }
  .app-header { align-items: flex-start; }
  .app-title { font-size: 21px; }
  .status-chip { display: none; }
  .metric-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .record-head { flex-direction: column; }
}
</style>
""", unsafe_allow_html=True)

runtime = Runtime()
st.sidebar.markdown('### Case Intelligence\n**Operations workspace**')
secured = bool(os.environ.get('TRIAGE_API_KEYS'))
if secured:
    token = st.sidebar.text_input('Access token', type='password')
    identity = authenticate(token)
    if not identity:
        st.info('Enter your team access token to use the assistant.')
        st.stop()
else:
    runtime.bootstrap_demo()
    identity = {'team': 'demo', 'role': 'admin'}
    st.sidebar.caption('Local demo mode. Configure access tokens before sharing with a team.')
team = identity['team']
if st.session_state.get('team') != team:
    st.session_state.pop('triage_result', None)
    st.session_state['team'] = team

st.markdown('<div class="app-header"><div><div class="app-title">Case Intelligence</div><div class="app-subtitle">Search precedent, diagnose impact, and cite source evidence</div></div><div class="status-chip">● Local workspace</div></div>', unsafe_allow_html=True)
st.sidebar.write(f'Team: {team} · Role: {identity["role"]}')
st.sidebar.caption(f'Data source: {runtime.store.path}')

# Filters sidebar
with st.sidebar.expander('Filters', expanded=True):
    filter_owner = st.text_input('Owner', placeholder='Filter by owner')
    filter_customer = st.text_input('Customer', placeholder='Filter by customer')
    filter_severity = st.selectbox('Severity', ['', 'S1', 'S2', 'S3', 'S4'])
    filter_environment = st.text_input('Environment', placeholder='prod, staging, dev...')
    filter_deployment = st.selectbox('Deployment Type', ['', 'kubernetes', 'docker', 'on-prem', 'cloud', 'aws', 'azure', 'gcp'])
    filter_root_cause = st.text_input('Root Cause Category', placeholder='configuration, network, code_defect...')
    filter_tag = st.text_input('Tag', placeholder='Filter by tag')

examples = {
    'Choose an example': '',
    'Find a case': 'CASE-8934',
    'Find a bug': 'BUG-3312',
    'Search a workaround': 'pool_size',
    'Gateway stall': 'Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning.',
    'Concurrent incident': 'Intermittent sync failures with connection reset on our gateway nodes.',
    'Novel issue': 'Completely novel storage anomaly on v5.0 with strange memory leaks.',
}
sample = st.sidebar.selectbox('Example searches', list(examples))
st.markdown('<div class="search-panel">', unsafe_allow_html=True)
with st.form('triage_form'):
    query = st.text_area('Problem statement', value=examples[sample],
                         placeholder='Enter a record ID or describe symptoms, versions, and affected systems...', height=112,
                         label_visibility='collapsed')
    context_left, context_right = st.columns(2)
    with context_left:
        version = st.text_input('Product version', placeholder='For example, v4.2')
    with context_right:
        component = st.text_input('Component', placeholder='For example, gateway')

    # Advanced filters
    with st.expander('Advanced Filters'):
        adv_left, adv_right = st.columns(2)
        with adv_left:
            adv_owner = st.text_input('Owner', placeholder='Filter by owner')
            adv_customer = st.text_input('Customer', placeholder='Filter by customer')
            adv_severity = st.selectbox('Severity', ['', 'S1', 'S2', 'S3', 'S4'])
        with adv_right:
            adv_environment = st.text_input('Environment', placeholder='prod, staging, dev...')
            adv_deployment = st.selectbox('Deployment Type', ['', 'kubernetes', 'docker', 'on-prem', 'cloud', 'aws', 'azure', 'gcp'])
            adv_root_cause = st.text_input('Root Cause Category', placeholder='configuration, network, code_defect...')
            adv_tag = st.text_input('Tag', placeholder='Filter by tag')

    ai_search = st.checkbox('Use Groq AI search (sends the query and selected record excerpts to Groq)')
    submitted = st.form_submit_button('Search evidence', type='primary', use_container_width=True)
st.markdown('</div>', unsafe_allow_html=True)
if submitted:
    try:
        with st.spinner('Searching evidence...'):
            # Combine sidebar and form filters (form takes precedence)
            filters = {
                'owner': adv_owner or filter_owner,
                'customer': adv_customer or filter_customer,
                'severity': adv_severity or filter_severity,
                'environment': adv_environment or filter_environment,
                'deployment_type': adv_deployment or filter_deployment,
                'root_cause_category': adv_root_cause or filter_root_cause,
                'tag': adv_tag or filter_tag,
            }
            # Remove empty filters
            filters = {k: v for k, v in filters.items() if v}
            st.session_state['triage_result'] = runtime.query(
                team, query, version or None, component or None, ai_search=ai_search, **filters
            )
        st.session_state['feedback_saved'] = False
    except ValueError as exc:
        st.error(str(exc))
        st.session_state.pop('triage_result', None)

with st.sidebar.expander('Recent history'):
    history = runtime.store.history(team)
    for entry in history[:10]:
        if st.button(entry['result'].get('query', 'Previous query')[:70], key=f'history-{entry["id"]}'):
            st.session_state['triage_result'] = entry['result']
            st.session_state['feedback_saved'] = False
    if not history:
        st.caption('No queries yet.')

result = st.session_state.get('triage_result')
if result and ('query' not in result or 'mode' not in result or any('source_record' not in c for c in result.get('precedent_cards', []))):
    st.session_state.pop('triage_result', None)
    result = None
    st.info('The assistant was updated. Submit your query again to use the current result format.')
if result:
    ai_result = result.get('ai_search')
    if ai_result:
        st.subheader('Groq AI search')
        st.caption({
            'grounded': 'Excerpts from related records. Check applicability to this ticket.',
            'local_evidence': 'Groq selected no citations. These excerpts passed the local relevance checks.',
            'lookup': 'Record ID lookup used the local index.',
            'catalog': 'The catalog lists all matching records from the team database.',
            'not_configured': 'Groq is not configured. These excerpts passed the local relevance checks.',
            'insufficient_evidence': 'No sufficiently relevant evidence was found. Try a case ID, an exact error code, or a more specific symptom.',
            'unavailable': 'Groq could not return valid citations. These excerpts passed the local relevance checks.',
        }[ai_result['status']])
        if ai_result['status'] == 'insufficient_evidence':
            st.stop()
        for selection in ai_result.get('explanations', []):
            label = 'Why Groq selected' if ai_result['status'] == 'grounded' else 'Why this matched'
            with st.expander(f"{label} {selection['record_id']}", expanded=True):
                st.text(f"Local relevance {selection['confidence']}/100 · {selection['verification']}")
                if selection['exact_error_match']:
                    st.text('The ticket and record share an exact error signature.')
                for row in selection['context']:
                    label = row['field'].replace('_', ' ').capitalize()
                    st.text(f"{label} · Ticket {row['ticket']} · Record {row['record']}")
                for evidence in selection['evidence']:
                    st.text(f"{evidence['field'].replace('_', ' ')} · {evidence['text']}")
                    terms = ', '.join(evidence['shared_terms'])
                    st.text(f'Shared search terms · {terms}' if terms else 'Matched an error signature from the query.')
                for difference in selection['differences']:
                    st.text(difference)
        if 'explanations' not in ai_result:
            for citation in ai_result['citations']:
                st.text(f"[{citation['record_id']}] {citation['field'].replace('_', ' ')}")
                st.text(citation['text'])
    hits = result.get('search_hits', [])
    if hits or result['mode'] == 'catalog':
        with st.expander(f'{len(hits)} matching records', expanded=result['mode'] == 'catalog'):
            if hits:
                st.dataframe(hits, hide_index=True, use_container_width=True, column_config={
                    'confidence': st.column_config.NumberColumn('Match confidence', format='%d/100'),
                    'symptoms': 'Recorded symptoms',
                    'why_matched': 'Why this matched',
                })
                data = runtime.store.load(team)
                if result['mode'] == 'catalog':
                    ids = {(hit['source'], hit['record_id']) for hit in hits}
                    matching = {source: [row for row in rows if (source, row[runtime.store.SOURCES[source]]) in ids]
                                for source, rows in data.items()}
                    st.download_button('Download matching records as JSON', json.dumps(matching, indent=2),
                                       'matching-records.json', 'application/json')
                selected_hit = st.selectbox('Inspect a record', hits, index=None, format_func=lambda hit: hit['record_id'])
                if selected_hit:
                    source = selected_hit['source']
                    record_id = selected_hit['record_id']
                    id_field = runtime.store.SOURCES[source]
                    record = next((row for row in data[source] if row[id_field] == record_id), None)
                    if record:
                        st.json(record)
    if result['mode'] == 'catalog':
        st.stop()
    cards = result['precedent_cards']
    lookup = result['mode'] == 'lookup'
    signals = result.get('signals', {})
    result_count = len(cards)
    verified_count = sum(card.get('verification_status') in ('confirmed', 'approved', 'verified') for card in cards)
    top_confidence = max((card['confidence'] for card in cards), default=0)
    alert_count = len(result.get('concurrent_incident_alerts', []))
    st.markdown(f'''<div class="metric-strip">
      <div class="metric-card"><div class="metric-label">Records</div><div class="metric-value">{result_count}</div></div>
      <div class="metric-card"><div class="metric-label">Verified</div><div class="metric-value">{verified_count}</div></div>
      <div class="metric-card"><div class="metric-label">Top confidence</div><div class="metric-value">{top_confidence}/100</div></div>
      <div class="metric-card"><div class="metric-label">Incident alerts</div><div class="metric-value">{alert_count}</div></div>
    </div>''', unsafe_allow_html=True)

    if cards:
        st.caption(f"Query: {result['query'][:240]}")
    else:
        st.info('No matching records found. Check the ID or add symptoms and component context.')

    if lookup:
        st.caption('Exact identity is separate from whether a documented fix applies to a new problem.')
    elif result['novel_issue']:
        st.warning('No strong verified precedent. Treat these records as investigation leads, not confirmed fixes.')

    for alert in result['concurrent_incident_alerts']:
        st.warning(f"Possible concurrent incident: {alert['case_id']} · {alert['symptoms']}")

    evidence_col, context_col = st.columns([2.1, 1], gap='medium')
    with evidence_col:
        st.markdown('### Evidence')
        for card in cards:
            record = card['source_record']
            alert_class = ' alert' if card.get('concurrent_match') else ''
            st.markdown(f'''<div class="record-card{alert_class}">
              <div class="record-head">
                <div><div class="record-id">{card['record_id']} · {card['category_label']}</div>
                <div class="record-meta">{card['match_label']} · {card['verification_status']}</div></div>
                <div class="score-badge">Confidence {card['confidence']}/100</div>
              </div>
            </div>''', unsafe_allow_html=True)
        for card in cards:
            with st.container(border=True):
                st.subheader(f"{card['record_id']} · {card['category_label']}")
                st.write(card['match_label'])
                if card.get('learned_relevance') is not None:
                    st.caption(f"Locally learned relevance estimate: {card['learned_relevance']:.0%}; not a fix-success probability.")
                record = card['source_record']

                # Display core metadata with extended fields
                meta_parts = [
                    f"Version: {record.get('product_version', 'unknown')}",
                    f"Component: {record.get('component', 'unknown')}",
                    f"Status: {record.get('status', 'unknown')}",
                    f"Verification: {card['verification_status']}",
                ]
                if record.get('owner'):
                    meta_parts.append(f"Owner: {record['owner']}")
                if record.get('team'):
                    meta_parts.append(f"Team: {record['team']}")
                if record.get('customer'):
                    meta_parts.append(f"Customer: {record['customer']}")
                if record.get('severity'):
                    meta_parts.append(f"Severity: {record['severity']}")
                if record.get('environment'):
                    meta_parts.append(f"Environment: {record['environment']}")
                if record.get('deployment_type'):
                    meta_parts.append(f"Deployment: {record['deployment_type']}")
                if record.get('root_cause_category'):
                    meta_parts.append(f"Root Cause Category: {record['root_cause_category']}")
                st.caption(" · ".join(meta_parts))

                # Group claims by category for better display
                core_fields = ('title', 'summary', 'symptoms', 'root_cause')
                extended_fields = ('owner', 'team', 'customer', 'environment', 'deployment_type',
                                  'impact', 'root_cause_category', 'tags', 'severity', 'status',
                                  'verification_status', 'fix_version', 'workaround', 'regression_window')
                playbook_fields = ('purpose', 'category', 'prerequisites', 'diagnostic_steps', 'verification_steps',
                                  'risk_level', 'estimated_duration', 'escalation_path')
                link_fields = ('affected_cases', 'applicable_cases', 'linked_bugs', 'linked_playbooks', 'related_cases')

                # Display core fields
                for claim in card['claims']:
                    if claim['field'] in core_fields:
                        st.write(f"{claim['field'].replace('_', ' ').title()}: {claim['text']} [{claim['record_id']}]")

                # Display extended fields in expander
                extended_claims = [c for c in card['claims'] if c['field'] in extended_fields]
                if extended_claims:
                    with st.expander("Extended Metadata"):
                        for claim in extended_claims:
                            st.write(f"{claim['field'].replace('_', ' ').title()}: {claim['text']} [{claim['record_id']}]")

                # Display playbook-specific fields
                playbook_claims = [c for c in card['claims'] if c['field'] in playbook_fields]
                if playbook_claims:
                    with st.expander("Playbook Details"):
                        for claim in playbook_claims:
                            st.write(f"{claim['field'].replace('_', ' ').title()}: {claim['text']} [{claim['record_id']}]")

                # Display linked items
                link_claims = [c for c in card['claims'] if c['field'] in link_fields]
                if link_claims:
                    with st.expander("Linked Items"):
                        for claim in link_claims:
                            st.write(f"{claim['field'].replace('_', ' ').title()}: {claim['text']} [{claim['record_id']}]")

                if card['next_steps']:
                    st.write('Documented actions' if lookup else 'Source actions — verify applicability before use')
                    for step in card['next_steps']:
                        st.write(f'- {step}')
                if card.get('diagnostic_only'):
                    st.caption('Diagnostic guidance only; this playbook does not establish a verified fix.')
                with st.expander('Why matched, differences and full source'):
                    st.write(card['why_matched'])
                    st.table(card['comparison'])
                    for difference in card['key_differences']:
                        st.write(difference)
                    st.json(record)
                    st.caption('All displayed source claims are checked against the referenced record.')
        with st.expander('Triage insights and extracted signals'):
            if lookup:
                st.caption('Operational hints are intended for problem descriptions, not ID lookup.')
            else:
                insights = result['insights']
                st.write(f"Suggested team: {insights['suggested_team']}")
                st.write(f"Suggested severity: {insights['suggested_severity']}")
                st.caption(insights['severity_reason'])
                st.write('Potential incident groups', insights['incident_clusters'])
                st.write('SLA deadlines', insights['sla'])
                st.caption(insights['sla_note'])
            st.json(result['signals'])
        export = report_text(result)
        email = EmailMessage()
        email['Subject'] = 'Case Intelligence report'
        email.set_content(export)
        col1, col2, col3 = st.columns(3)
        col1.download_button('Download JSON', json.dumps(result, indent=2), 'triage-report.json', 'application/json')
        col2.download_button('Download text', export, 'triage-report.txt', 'text/plain')
        col3.download_button('Download email draft', email.as_bytes(), 'triage-report.eml', 'message/rfc822')
        with st.expander('Copy report'):
            st.code(export, language=None)
        with st.form('feedback_form'):
            selected = st.selectbox('Record to review', ['No record'] + [c['record_id'] for c in cards])
            verdict = st.radio('Was this record relevant?', ['helpful', 'not_helpful', 'knowledge_gap', 'confirmed_fix'], horizontal=True)
            resolution_note = ''
            applied_steps = []
            if verdict == 'confirmed_fix':
                resolution_note = st.text_area('Observed resolution')
                selected_card = next((c for c in cards if c['record_id'] == selected), None)
                applied_steps = st.multiselect('Documented actions applied', selected_card['next_steps'] if selected_card else [])
            save = st.form_submit_button('Save feedback', disabled=st.session_state.get('feedback_saved', False))
        if save:
            try:
                runtime.feedback(team, result['query'], verdict, None if selected == 'No record' else selected,
                                resolution_note=resolution_note, applied_steps=applied_steps,
                                **result.get('input_context', {}))
                st.session_state['feedback_saved'] = True
                st.success('Feedback saved locally.')
            except ValueError as exc:
                st.error(str(exc))

if identity['role'] == 'admin':
    with st.expander('Admin: data, playbooks and local learning'):
        st.caption('Changes apply only to this team. Source JSON demo files are preserved.')
        diagnostics = runtime.diagnostics(team)
        st.write('Broken case links', diagnostics['broken_links'])
        source = st.selectbox('Import destination', ['cases', 'bugs', 'playbooks'])
        uploaded = st.file_uploader('Import a JSON array (upserts matching IDs)', type=['json'])
        if st.button('Validate and import', disabled=uploaded is None):
            try:
                records = json.loads(uploaded.getvalue())
                count = runtime.store.upsert(team, source, records)
                st.success(f'Imported {count} records. Submit a query again to see the updated data.')
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
        books = runtime.store.load(team)['playbooks']
        chosen = st.selectbox('Edit playbook', ['New playbook'] + [b['playbook_id'] for b in books])
        initial = next((b for b in books if b['playbook_id'] == chosen), {'playbook_id': 'PB-NEW', 'title': '', 'status': 'draft', 'verification_status': 'draft', 'purpose': 'diagnostic', 'actions': [], 'match_keywords': []})
        with st.form('curation'):
            edited = st.text_area('Playbook JSON', json.dumps(initial, indent=2), height=180)
            approved = st.checkbox('I reviewed the source evidence and approve this playbook')
            save_book = st.form_submit_button('Save playbook')
        if save_book:
            try:
                book = json.loads(edited)
                book['status'] = book['verification_status'] = 'approved' if approved else 'draft'
                runtime.store.upsert(team, 'playbooks', [book])
                st.success('Playbook saved.')
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
        st.write('Local relevance model', diagnostics['model'])
        if st.button('Train and evaluate from feedback'):
            st.json(runtime.train(team))
        for i, gap in enumerate(diagnostics['knowledge_gaps']):
            st.write(gap['title'], gap['examples'])
            if st.button('Create draft for review', key=f'gap-{i}'):
                runtime.store.upsert(team, 'playbooks', [gap['draft']])
                st.success('Draft created with no invented actions. Review it in the playbook editor.')
