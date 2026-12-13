"""
One-Touch Ingestion - UI (v2)
Thin front end over the Fabric notebook nb_one_touch_ingestion. All logic lives in the notebook.
Flow: form -> request row -> notebook(propose) -> proposal -> Approve -> notebook(onboard) -> live progress -> result
(Source file is pure ASCII on purpose: icons are HTML entities so no encoding issues on Windows.)
"""
import json, struct, time, html
import pandas as pd
import pyodbc
import requests
import streamlit as st
from azure.identity import DefaultAzureCredential

# ------------------------------------------------------------------ settings
SQL_SERVER    = "pyraerytwi6evplmuehqmhe6ba-gfpm45l4ocnurmumdc6rchx2ea.database.fabric.microsoft.com,1433"
SQL_DB        = "sqldb_framework-41ee8075-da36-4e4d-8b9d-f4b81f48df38"
ODBC_DRIVER   = "ODBC Driver 17 for SQL Server"
WORKSPACE_ID  = "75ce5e31-707c-489b-b28c-18bd111efa20"   # LN-Ingestion
NOTEBOOK_NAME = "nb_one_touch_ingestion"
FABRIC        = "https://api.fabric.microsoft.com/v1"
SCHEDULES     = {"hourly": "Every hour", "4x_daily": "4 times a day", "daily": "Daily", "weekly": "Weekly"}
PATTERN_ICON  = {"database": "&#128451;", "file_drop": "&#128229;", "rest_api": "&#127760;", "sharepoint": "&#128196;"}

st.set_page_config(page_title="One-Touch Ingestion", page_icon="\u26a1", layout="wide")

# ------------------------------------------------------------------ look and feel
st.markdown("""
<style>
#MainMenu, footer, header {visibility: hidden;}
.block-container {padding-top: 1.2rem; max-width: 1250px;}
.hero {background: linear-gradient(120deg,#0f172a 0%,#312e81 55%,#0e7490 100%); border-radius: 20px;
       padding: 30px 34px; color: #fff; position: relative; overflow: hidden; margin-bottom: 18px;}
.hero h1 {margin: 0; font-size: 2.2rem; font-weight: 800; color: #fff; letter-spacing: -0.5px;}
.hero p {margin: .5rem 0 .8rem; color: #cbd5e1; max-width: 780px; font-size: 1.0rem;}
.hero .orb {position: absolute; border-radius: 50%; filter: blur(2px);}
.hero .o1 {width: 280px; height: 280px; right: -60px; top: -90px;
           background: radial-gradient(circle,#22d3ee66,transparent 70%); animation: float 7s ease-in-out infinite;}
.hero .o2 {width: 180px; height: 180px; right: 220px; bottom: -110px;
           background: radial-gradient(circle,#a78bfa55,transparent 70%); animation: float 9s ease-in-out infinite reverse;}
@keyframes float {0%,100% {transform: translateY(0)} 50% {transform: translateY(20px)}}
.pill {display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: .76rem;
       background: #ffffff1f; color: #e0f2fe; margin-right: 6px; border: 1px solid #ffffff2a;}

.scan {display: flex; align-items: center; gap: 26px; padding: 22px 26px; border-radius: 18px;
       background: #0f172a; color: #e2e8f0; margin: 10px 0 18px;}
.radar {width: 84px; height: 84px; border-radius: 50%; position: relative; flex: 0 0 auto;
        border: 2px solid #22d3ee55; background: radial-gradient(circle,#22d3ee33 0 22%,transparent 23%);}
.radar::before {content: ""; position: absolute; inset: 18px; border-radius: 50%; border: 1px dashed #22d3ee55;}
.radar::after {content: ""; position: absolute; inset: 0; border-radius: 50%;
               background: conic-gradient(from 0deg,#22d3eecc,transparent 28%); animation: spin 1.3s linear infinite;}
@keyframes spin {to {transform: rotate(360deg)}}
.scan h3 {margin: 0 0 6px; color: #fff; font-size: 1.15rem;}
.scan .what span {display: inline-block; margin: 3px 6px 3px 0; padding: 3px 10px; border-radius: 8px;
                  background: #1e293b; font-size: .8rem; color: #a5f3fc; animation: blink 2.4s infinite;}
.scan .what span:nth-child(2) {animation-delay: .6s} .scan .what span:nth-child(3) {animation-delay: 1.2s}
.scan .what span:nth-child(4) {animation-delay: 1.8s}
@keyframes blink {0%,100% {opacity: .35} 50% {opacity: 1}}
.scan .meta {font-size: .82rem; color: #94a3b8; margin-top: 6px;}

.flow {display: flex; align-items: flex-start; margin: 22px 0 8px; padding: 22px 18px 8px;
       background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 18px;}
.node {flex: 0 0 auto; width: 120px; text-align: center;}
.dot {width: 58px; height: 58px; border-radius: 50%; margin: 0 auto; display: flex; align-items: center;
      justify-content: center; font-size: 24px; border: 2px solid #cbd5e1; background: #fff; color: #94a3b8;
      transition: all .4s;}
.node.done .dot {background: #10b981; border-color: #10b981; color: #fff; transform: scale(1.02);}
.node.active .dot {border-color: #6366f1; color: #4f46e5; background: #eef2ff; animation: pulse 1.2s infinite;}
@keyframes pulse {0% {box-shadow: 0 0 0 0 #6366f199} 70% {box-shadow: 0 0 0 18px #6366f100} 100% {box-shadow: 0 0 0 0 #6366f100}}
.label {font-size: .8rem; margin-top: 9px; color: #334155; font-weight: 600;}
.node .sub {font-size: .7rem; color: #94a3b8; margin-top: 2px;}
.link {flex: 1; height: 5px; border-radius: 5px; background: #e2e8f0; margin-top: 28px;}
.link.done {background: #10b981;}
.link.active {background: repeating-linear-gradient(90deg,#6366f1 0 14px,#c7d2fe 14px 28px);
              background-size: 56px 5px; animation: stream .7s linear infinite;}
@keyframes stream {from {background-position: 0 0} to {background-position: 56px 0}}

.finding {padding: 9px 13px; border-left: 4px solid #10b981; background: #f0fdf4; border-radius: 8px;
          margin: 7px 0; font-size: .93rem; color: #14532d; opacity: 0; animation: fadein .55s ease forwards;}
.finding.pii {border-left-color: #f59e0b; background: #fffbeb; color: #78350f;}
@keyframes fadein {from {opacity: 0; transform: translateY(8px)} to {opacity: 1; transform: none}}
.cfg {border: 1px solid #e2e8f0; border-radius: 16px; overflow: hidden; background: #fff;}
.cfg .head {background: linear-gradient(90deg,#312e81,#0e7490); color: #fff; padding: 12px 16px; font-weight: 700;}
.cfg table {width: 100%; border-collapse: collapse; font-size: .9rem;}
.cfg td {padding: 9px 16px; border-top: 1px solid #f1f5f9;}
.cfg td:first-child {color: #64748b; width: 42%;}
.cfg td:last-child {font-weight: 600; color: #0f172a;}
.chip {display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: .75rem; margin: 2px 4px 2px 0;
       background: #fef3c7; color: #92400e; font-weight: 600;}
.chip.ok {background: #dcfce7; color: #166534;} .chip.blue {background: #e0e7ff; color: #3730a3;}

.done-card {border-radius: 20px; padding: 26px 30px; color: #fff; margin-top: 16px;
            background: linear-gradient(120deg,#065f46,#047857 50%,#0e7490); position: relative; overflow: hidden;}
.done-card h2 {margin: 0 0 4px; color: #fff;}
.done-card .grid {display: grid; grid-template-columns: repeat(4,1fr); gap: 14px; margin-top: 18px;}
.done-card .m {background: #ffffff1c; border: 1px solid #ffffff30; border-radius: 14px; padding: 12px 14px;}
.done-card .m b {display: block; font-size: 1.45rem;} .done-card .m span {font-size: .78rem; color: #d1fae5;}
.done-card a {color: #a5f3fc; font-weight: 700;}

.src {border: 1px solid #e2e8f0; border-radius: 16px; padding: 14px 16px; background: #fff; margin-bottom: 12px;
      transition: transform .2s, box-shadow .2s;}
.src:hover {transform: translateY(-2px); box-shadow: 0 8px 22px #0f172a14;}
.src .t {font-weight: 700; color: #0f172a;} .src .s {font-size: .8rem; color: #64748b; margin-top: 3px;}
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ plumbing
@st.cache_resource
def credential():
    return DefaultAzureCredential(exclude_interactive_browser_credential=False)

def token(scope):
    return credential().get_token(scope).token

def sql(query, params=()):
    raw = token("https://database.windows.net/.default").encode("utf-16-le")
    tok = struct.pack(f"<I{len(raw)}s", len(raw), raw)
    conn = (f"Driver={{{ODBC_DRIVER}}};Server=tcp:{SQL_SERVER};Database={SQL_DB};"
            "Encrypt=yes;Connection Timeout=60;")
    with pyodbc.connect(conn, attrs_before={1256: tok}, autocommit=True) as cn:
        cur = cn.cursor()
        cur.execute(query, *params)
        if cur.description:
            return pd.DataFrame([tuple(r) for r in cur.fetchall()], columns=[c[0] for c in cur.description])

def fabric(method, url, body=None):
    url = url if url.startswith("http") else FABRIC + url
    r = requests.request(method, url, json=body,
                         headers={"Authorization": f"Bearer {token('https://api.fabric.microsoft.com/.default')}"})
    if r.status_code >= 400:
        raise RuntimeError(f"Fabric API {r.status_code}: {r.text}")
    return r

@st.cache_data(show_spinner=False)
def notebook_id():
    items = fabric("GET", f"/workspaces/{WORKSPACE_ID}/items?type=Notebook").json()["value"]
    return next(i["id"] for i in items if i["displayName"] == NOTEBOOK_NAME)

def run_notebook(mode, request_id):
    r = fabric("POST", f"/workspaces/{WORKSPACE_ID}/items/{notebook_id()}/jobs/instances?jobType=RunNotebook",
               {"executionData": {"parameters": {
                   "mode":       {"value": mode, "type": "string"},
                   "request_id": {"value": str(request_id), "type": "int"}}}})
    return r.headers["Location"]

def request_row(rid):
    return sql("SELECT status, progress, proposal, findings, result FROM ctl.onboarding_request WHERE request_id = ?",
               (rid,)).iloc[0]

def wait_for(job_url, rid, target_status, render):
    """Live view: re-render from the request row (written by the notebook) until done or failed."""
    ph, t0, job_status = st.empty(), time.time(), "Submitted"
    while True:
        row = request_row(rid)
        ph.markdown(render(row, job_status, int(time.time() - t0)), unsafe_allow_html=True)
        if row.status == target_status:
            return True
        job_status = fabric("GET", job_url).json().get("status", job_status)
        if job_status in ("Failed", "Cancelled", "Deduped") or (job_status == "Completed" and request_row(rid).status != target_status):
            job = fabric("GET", job_url).json()
            reason = (job.get("failureReason") or {}).get("message", "See the notebook run in Fabric for details.")
            ph.empty()
            st.error(f"One-Touch stopped: {reason}")
            sql("UPDATE ctl.onboarding_request SET status = 'failed', updated_at = SYSUTCDATETIME() WHERE request_id = ?", (rid,))
            return False
        time.sleep(3)

# ------------------------------------------------------------------ renderers
def render_scan(location):
    def _r(row, job_status, secs):
        return f"""
        <div class="scan"><div class="radar"></div><div>
          <h3>Analysing your source&hellip;</h3>
          <div class="what"><span>detecting pattern</span><span>sampling the source</span>
                            <span>profiling columns</span><span>finding keys, changes &amp; PII</span></div>
          <div class="meta">{html.escape(location[:110])}<br>Fabric notebook job: <b>{job_status}</b> &middot; {secs}s</div>
        </div></div>"""
    return _r

ONBOARD_STEPS = [("Register", "guardrails", "&#128221;"), ("Build pipeline", "from approved pattern", "&#9881;"),
                 ("Schedule", "own trigger", "&#9200;"), ("Assign owner", "accountability", "&#128100;"),
                 ("First load", "landed natively", "&#9654;"), ("Raw table ready", "typed Delta", "&#128230;")]
PROGRESS_DONE = {None: 0, "": 0, "registering": 0, "registered": 1, "pipeline_created": 2,
                 "scheduled": 3, "owned": 4, "landed": 5, "loaded": 6}

def flow_html(done):
    out = ['<div class="flow">']
    for i, (label, sub, icon) in enumerate(ONBOARD_STEPS):
        cls = "done" if i < done else ("active" if i == done else "")
        out.append(f'<div class="node {cls}"><div class="dot">{"&#10003;" if i < done else icon}</div>'
                   f'<div class="label">{label}</div><div class="sub">{sub}</div></div>')
        if i < len(ONBOARD_STEPS) - 1:
            lcls = "done" if i + 1 < done else ("active" if i + 1 == done else "")
            out.append(f'<div class="link {lcls}"></div>')
    out.append("</div>")
    return "".join(out)

def render_onboard(row, job_status, secs):
    done = 6 if row.status == "onboarded" else PROGRESS_DONE.get(row.progress, 0)
    return flow_html(done) + f'<div style="color:#64748b;font-size:.82rem;margin:4px 6px">Fabric notebook job: <b>{job_status}</b> &middot; {secs}s</div>'

def proposal_html(proposal, findings):
    opts = json.loads(proposal["pattern_options"])
    pii = opts.get("pii_columns", [])
    f_html = "".join(
        f'<div class="finding {"pii" if "PII" in f else ""}" style="animation-delay:{i * 0.35:.2f}s">'
        f'{"&#9888;" if "PII" in f else "&#10003;"} {html.escape(f)}</div>' for i, f in enumerate(findings))
    rows = {
        "Pattern": f'{PATTERN_ICON.get(proposal["pattern"], "")} {proposal["pattern"]} <span class="chip ok">approved</span>',
        "Pipeline to create": f'<code>{proposal["pipeline_name"]}</code>',
        "Schedule": f'every {proposal["frequency_minutes"]} minutes',
        "Load type": proposal["load_type"],
        "Primary key": f'<span class="chip blue">{html.escape(proposal["primary_keys"] or "-")}</span>',
        "Owner": proposal["owner"],
        "Lands in": f'<code>landing/{proposal["source_system"]}/{proposal["object_name"]}</code>',
        "PII to mask": "".join(f'<span class="chip">{html.escape(c)}</span>' for c in pii) or "none detected",
    }
    table = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows.items())
    return f_html, f'<div class="cfg"><div class="head">&#9881; Configuration to be registered</div><table>{table}</table></div>'

def done_html(res, proposal):
    link = f"https://app.fabric.microsoft.com/groups/{WORKSPACE_ID}/pipelines/{res.get('pipeline_id')}" if res.get("pipeline_id") else None
    return f"""
    <div class="done-card">
      <h2>&#127881; {html.escape(str(res.get('pipeline')))} is live</h2>
      <div>Onboarded from an approved pattern, scheduled, owned by <b>{html.escape(proposal['owner'])}</b>. Landed and available as a typed Delta table, ready to query.</div>
      <div class="grid">
        <div class="m"><b>{res.get('rows', 0):,}</b><span>records landed</span></div>
        <div class="m"><b>{res.get('raw_rows', 0):,}</b><span>rows in {html.escape(str(res.get('raw_table') or 'raw'))}</span></div>
        <div class="m"><b>{res.get('first_run')}</b><span>first run</span></div>
        <div class="m"><b>{proposal['frequency_minutes']} min</b><span>schedule</span></div>
      </div>
      {f'<div style="margin-top:14px"><a href="{link}" target="_blank">Open the pipeline in Fabric &rarr;</a></div>' if link else ''}
    </div>"""

# ------------------------------------------------------------------ page
@st.cache_data(ttl=300, show_spinner=False)
def reference():
    user = sql("SELECT SUSER_SNAME() AS u").iloc[0, 0]
    conns = sql("SELECT DISTINCT connection_name FROM ctl.ingestion_config WHERE is_active = 1 ORDER BY 1").connection_name.tolist()
    pats = sql("SELECT pattern, COUNT(*) AS sources FROM ctl.ingestion_config WHERE is_active = 1 GROUP BY pattern")
    return user, conns, pats

try:
    user, connections, patterns = reference()
except Exception as e:
    st.error(f"Can't reach the control database: {e}")
    st.stop()

total = int(patterns.sources.sum())
st.markdown(f"""
<div class="hero"><div class="orb o1"></div><div class="orb o2"></div>
  <h1>&#9889; One-Touch Ingestion</h1>
  <p>Bring new data into the lakehouse from an <b>approved ingestion pattern</b> &mdash; no pipeline development.
     One-Touch analyses the source, proposes the configuration, and after your approval builds your own
     scheduled pipeline and runs the first load.</p>
  <span class="pill">{len(patterns)} approved patterns</span><span class="pill">{total} live sources</span>
  <span class="pill">{len(connections)} approved connections</span><span class="pill">signed in: {html.escape(user)}</span>
</div>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### Approved patterns")
    for _, r in patterns.iterrows():
        st.markdown(f'{PATTERN_ICON.get(r.pattern, "")} **{r.pattern}** &nbsp;<span class="chip ok">{r.sources} sources</span>',
                    unsafe_allow_html=True)
    st.markdown("### Approved connections")
    st.caption("Created once by IT - developers only pick one.")
    for c in connections:
        st.markdown(f"`{c}`")

tab_new, tab_mine = st.tabs(["New request", "Onboarded sources"])

with tab_new:
    with st.form("request"):
        c1, c2 = st.columns(2)
        source_system   = c1.text_input("Source system", "shop")
        object_name     = c2.text_input("Data object", "orders_v2")
        connection_name = c1.selectbox("Approved connection", connections,
                                       index=connections.index("github_raw") if "github_raw" in connections else 0)
        schedule        = c2.selectbox("How often", list(SCHEDULES), index=1, format_func=SCHEDULES.get)
        source_location = st.text_input("Where is the data?  (API URL, inbox folder, schema.table or SharePoint file)")
        owner           = c1.text_input("Owning team", "commercial")
        with st.expander("Optional overrides"):
            pk_override = st.text_input("Primary key(s), comma separated")
            wm_override = st.text_input("Watermark column")
        go = st.form_submit_button("Analyse source", type="primary", use_container_width=True)

    if go:
        if not source_location.strip():
            st.warning("Tell One-Touch where the data is.")
            st.stop()
        inputs = {"source_system": source_system, "object_name": object_name, "connection_name": connection_name,
                  "source_location": source_location.strip(), "schedule": schedule, "owner": owner,
                  "primary_keys_override": pk_override, "watermark_override": wm_override}
        rid = int(sql("INSERT INTO ctl.onboarding_request (requested_by, inputs, status) "
                      "OUTPUT INSERTED.request_id VALUES (SUSER_SNAME(), ?, 'proposing')",
                      (json.dumps(inputs),)).iloc[0, 0])
        st.session_state.rid = rid
        if not wait_for(run_notebook("propose", rid), rid, "proposed", render_scan(source_location.strip())):
            st.session_state.rid = None

    rid = st.session_state.get("rid")
    if rid:
        row = request_row(rid)
        if row.status in ("proposed", "onboarding", "onboarded") and row.proposal:
            proposal, findings = json.loads(row.proposal), json.loads(row.findings)
            f_html, cfg_html = proposal_html(proposal, findings)
            st.markdown(f"#### Proposal &middot; request #{rid}", unsafe_allow_html=True)
            left, right = st.columns([5, 4])
            left.markdown("**What One-Touch found**" + f_html, unsafe_allow_html=True)
            right.markdown(cfg_html, unsafe_allow_html=True)

            if row.status == "proposed":
                st.write("")
                a, r_, _ = st.columns([2, 1, 4])
                if a.button("Approve & onboard", type="primary", use_container_width=True):
                    sql("UPDATE ctl.onboarding_request SET status = 'onboarding', progress = NULL, updated_at = SYSUTCDATETIME() WHERE request_id = ?", (rid,))
                    if wait_for(run_notebook("onboard", rid), rid, "onboarded", render_onboard):
                        st.session_state.celebrate = True
                        st.rerun()
                if r_.button("Reject", use_container_width=True):
                    sql("UPDATE ctl.onboarding_request SET status = 'rejected', updated_at = SYSUTCDATETIME() WHERE request_id = ?", (rid,))
                    st.session_state.rid = None
                    st.rerun()

            if row.status == "onboarded":
                st.markdown(flow_html(6), unsafe_allow_html=True)
                st.markdown(done_html(json.loads(row.result), proposal), unsafe_allow_html=True)
                if st.session_state.pop("celebrate", False):
                    st.balloons()
                st.write("")
                if st.button("Start a new request"):
                    st.session_state.rid = None
                    st.rerun()

with tab_mine:
    mine = sql("""
        SELECT c.source_id, c.source_system, c.object_name, c.pattern, c.own_pipeline, c.owner,
               r.status AS last_run, r.rows_copied AS last_rows, r.run_at AS last_run_at
        FROM ctl.ingestion_config c
        OUTER APPLY (SELECT TOP 1 status, rows_copied, run_at FROM ctl.run_log l
                     WHERE l.source_id = c.source_id ORDER BY run_log_id DESC) r
        WHERE c.own_pipeline IS NOT NULL
        ORDER BY c.source_id DESC""")
    if mine is None or mine.empty:
        st.info("No sources onboarded through One-Touch yet.")
    else:
        cols = st.columns(3)
        for i, r in mine.iterrows():
            ok = r.last_run == "Succeeded"
            cols[i % 3].markdown(f"""
            <div class="src"><div class="t">{PATTERN_ICON.get(r.pattern, "")} {html.escape(r.own_pipeline)}</div>
              <div class="s">{r.source_system}.{r.object_name} &middot; owner <b>{html.escape(str(r.owner))}</b></div>
              <div style="margin-top:8px"><span class="chip {'ok' if ok else ''}">{r.last_run or 'not run'}</span>
                <span class="chip blue">{int(r.last_rows or 0):,} rows</span></div>
              <div class="s">last run {str(r.last_run_at)[:16] if r.last_run_at is not None else '-'}</div></div>""",
                unsafe_allow_html=True)
    st.markdown("**Request audit trail**")
    st.dataframe(sql("SELECT TOP 20 request_id, requested_by, requested_at, status, progress FROM ctl.onboarding_request ORDER BY request_id DESC"),
                 hide_index=True, use_container_width=True)
