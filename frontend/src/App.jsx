import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Copy,
  Layers3,
  MessageSquareText,
  Sparkles,
} from "lucide-react";
import * as api from "./ticketApi";
import AnalystOutcome from "./AnalystOutcome";

function Source({ citation, run }) {
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  async function load(event) {
    if (!event.currentTarget.open || detail) return;
    setError("");
    try {
      setDetail(await api.getSource(citation.source_id, run.index_version));
    } catch (e) {
      setError(e.message + " Close and reopen to retry.");
    }
  }
  return (
    <details onToggle={load}>
      <summary>
        {run.candidates.find((c) => c.source_id === citation.source_id)
          ?.title || citation.source_id}
      </summary>
      <blockquote>{citation.excerpt}</blockquote>
      <p>{citation.support_reason}</p>
      <small>
        {error || detail?.procedure || detail?.description || "Loading source…"}
      </small>
    </details>
  );
}

function Recommendation({ run, copy }) {
  const [error, setError] = useState("");
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    api
      .acknowledge(run.run_id)
      .then(() => active && setError(""))
      .catch((e) => active && setError(e.message));
    return () => {
      active = false;
    };
  }, [run.run_id, attempt]);
  return (
    <div className="answer-card">
      <h3>
        <Sparkles size={18} /> Suggested reply
      </h3>
      <p>{run.summary}</p>
      <small>
        {run.evidence_strength} evidence · {run.evidence_strength_reason}
      </small>
      {run.suggestions.map((s) => (
        <section key={s.suggestion_id}>
          <strong>{s.title}</strong>
          <p>{s.summary}</p>
          <p>{s.applicability_reason}</p>
          {s.prerequisites.map((p) => (
            <p key={p}>{p}</p>
          ))}
          <ol>
            {s.steps.map((step) => (
              <li key={step.step_id}>
                {step.instruction}
                {step.citations.map((c, i) => (
                  <Source key={i} citation={c} run={run} />
                ))}
              </li>
            ))}
          </ol>
          <CopyButton
            onClick={() =>
              copy(
                [
                  ...s.prerequisites,
                  ...s.steps.map((step) => step.instruction),
                ].join("\n"),
              )
            }
          />
        </section>
      ))}
      <small>
        Related sources · {run.candidates.map((c) => c.title).join(", ")}
      </small>
      {error && (
        <p role="status">
          {error}{" "}
          <button onClick={() => retry(attempt + 1)}>
            Retry display receipt
          </button>
        </p>
      )}
    </div>
  );
}

function CopyButton({ onClick }) {
  return (
    <button className="copy" onClick={onClick}>
      <Copy size={16} />
      Copy to reply
    </button>
  );
}

function Message({ message, copy }) {
  if (message.kind === "recommendation")
    return <Recommendation run={message.run} copy={copy} />;
  if (message.kind === "question")
    return (
      <div className="user-bubble">
        <b>Your question</b>
        <p>{message.text}</p>
      </div>
    );
  return (
    <article className="answer-card">
      <h3>{message.kind === "handoff" ? "Needs review" : "Suggested reply"}</h3>
      <p>{message.text}</p>
      {message.source && (
        <>
          <small>Source · {message.source}</small>
          <CopyButton onClick={() => copy(message.text)} />
        </>
      )}
    </article>
  );
}

const blank = { draft: "", question: "", messages: [], feedback: "" };
const diagnosticFields = [
  ["application", "Application", 100],
  ["app_version", "Application version", 50],
  ["environment", "Environment", 100],
  ["exact_error", "Exact error", 1000],
];

function NewTicket({ onCreated, onClose }) {
  const [form, setForm] = useState(() => JSON.parse(sessionStorage.getItem("ticket-desk.intake") || "null") || {title:"", description:"", impact:"", urgency:""});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  function edit(name, value) {
    const next = {...form, [name]:value};
    setForm(next);
    sessionStorage.setItem("ticket-desk.intake", JSON.stringify(next));
  }
  async function submit(event) {
    event.preventDefault();
    if (busy || !form.title.trim() || !form.description.trim()) return;
    setBusy(true); setError("");
    try {
      const payload = {title:form.title.trim(), description:form.description.trim(), impact:form.impact || null, urgency:form.urgency || null};
      for (const [name] of diagnosticFields) {
        const value = form[name]?.trim();
        if (value) payload[name] = value;
      }
      const saved = JSON.parse(sessionStorage.getItem("ticket-desk.pending-intake") || "null");
      const key = saved?.body === JSON.stringify(payload) ? saved.key : crypto.randomUUID();
      sessionStorage.setItem("ticket-desk.pending-intake", JSON.stringify({body:JSON.stringify(payload),key}));
      const ticket = await api.createTicket(payload, key);
      sessionStorage.removeItem("ticket-desk.pending-intake");
      sessionStorage.removeItem("ticket-desk.intake");
      onCreated(ticket);
    } catch (e) { setError(e.message); setBusy(false); }
  }
  return <div className="modal-backdrop"><section role="dialog" aria-modal="true" aria-labelledby="intake-title" className="intake">
    <h2 id="intake-title">New ticket</h2>
    {!api.demo && !form.title && !form.description && <button className="copy" onClick={() => {
      const example = {
        title: "Finance App login sends me back to sign-in",
        description: "Login loops after entering my password on version 5.2. FIN-SESSION-12.",
        application: "Finance App", app_version: "5.2", environment: "Production",
        exact_error: "FIN-SESSION-12", impact: "high", urgency: "medium",
      };
      setForm(example);
      sessionStorage.setItem("ticket-desk.intake", JSON.stringify(example));
    }}>Fill example ticket</button>}
    <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <label htmlFor="ticket-title">Title</label>
        <input autoFocus id="ticket-title" maxLength={200} required value={form.title} onChange={e=>edit("title",e.target.value)}/>
        <label htmlFor="ticket-description">Description</label>
        <textarea id="ticket-description" maxLength={12000} required value={form.description} onChange={e=>edit("description",e.target.value)}/>
        <details>
          <summary>Diagnostic context (optional)</summary>
          {diagnosticFields.map(([name, label, maxLength]) => (
            <React.Fragment key={name}>
              <label htmlFor={`ticket-${name}`}>{label}</label>
              <input id={`ticket-${name}`} maxLength={maxLength} value={form[name] || ""}
                onChange={(event) => edit(name, event.target.value)} />
            </React.Fragment>
          ))}
        </details>
        {["impact","urgency"].map(name=><React.Fragment key={name}><label htmlFor={name}>{name === "impact" ? "Impact" : "Urgency"}</label>
          <select id={name} value={form[name]} onChange={e=>edit(name,e.target.value)}><option value="">Unknown</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></React.Fragment>)}
      </fieldset>
      <p role="status">{error}</p>
      <div className="intake-actions"><button type="button" className="copy" disabled={busy} onClick={onClose}>Cancel</button>
        <button className="primary" disabled={busy || !form.title.trim() || !form.description.trim()}>{busy ? "Creating…" : "Create ticket"}</button></div>
    </form>
  </section></div>;
}
export default function App() {
  const [creating, setCreating] = useState(false);
  const [queue, setQueue] = useState([]);
  const [queueError, setQueueError] = useState("");
  const [loading, setLoading] = useState(true);
  const [lookup, setLookup] = useState("");
  const [id, select] = useState("");
  const [work, setWork] = useState({});
  const replyInput = useRef(null);
  const log = useRef(null);
  const state = work[id] || blank;
  const ticket = state.ticket;
  const run = state.messages.find((m) => m.run)?.run;
  const classification = run?.classification;
  function change(key, update) {
    setWork((all) => {
      const prior = all[key] || blank;
      return {
        ...all,
        [key]: {
          ...prior,
          ...(typeof update === "function" ? update(prior) : update),
        },
      };
    });
  }
  async function loadDetail(key) {
    change(key, { detailError: "" });
    try {
      const ticket = await api.getTicket(key);
      change(key, { ticket });
      setQueue((rows) => rows.map((r) => (r.id === key ? ticket : r)));
    } catch (e) {
      change(key, { detailError: e.message });
    }
  }
  function open(key) {
    select(key);
    if (!api.demo) {
      const url = new URL(location.href);
      url.searchParams.set("ticket", key);
      history.replaceState(null, "", url);
    }
    if (!work[key]?.ticket) loadDetail(key);
  }
  async function start() {
    setLoading(true);
    setQueueError("");
    try {
      const rows = await api.listTickets();
      setQueue(rows);
      if (rows.length) open(rows[0].id);
    } catch (e) {
      setQueueError(e.message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    start();
  }, []);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [id, state.messages, state.busy]);
  function lookupTicket(event) {
    event.preventDefault();
    const key = lookup.trim();
    if (!key) return;
    if (!queue.some((r) => r.id === key))
      setQueue((rows) => [...rows, { id: key, title: key }]);
    open(key);
    setLookup("");
  }
  async function ask(question = "", retry = false) {
    const key = id;
    if (!ticket || state.busy) return;
    const requestId = retry ? state.retry.key : crypto.randomUUID();
    change(key, (s) => ({
      busy: true,
      askError: "",
      retry: null,
      question: question ? "" : s.question,
      messages:
        question && !retry
          ? [...s.messages, { kind: "question", text: question }]
          : s.messages,
    }));
    try {
      const message = question
        ? await api.followUp(key, question, requestId)
        : await api.analyze(ticket);
      change(key, (s) => ({ messages: [...s.messages, message], busy: false }));
      if (message.run?.status === "escalated") loadDetail(key);
    } catch (e) {
      change(key, {
        busy: false,
        askError: e.message,
        retry: { question, key: requestId },
      });
    }
  }
  function copy(text) {
    change(id, (s) => ({
      draft: s.draft.trim() ? s.draft + "\n\n" + text : text,
      feedback: "",
    }));
    replyInput.current?.focus();
  }
  async function submit(event) {
    event.preventDefault();
    const text = state.draft;
    if (!text.trim() || state.saving) return;
    const key = id;
    const storageKey =
      "ticket-desk.pending." + import.meta.env.VITE_API_BASE_URL + "." + key;
    change(key, { saving: true, feedback: "" });
    try {
      const pending = JSON.parse(sessionStorage.getItem(storageKey) || "null");
      const requestId =
        pending?.text === text ? pending.key : crypto.randomUUID();
      sessionStorage.setItem(
        storageKey,
        JSON.stringify({ text, key: requestId }),
      );
      await api.saveReply(key, text, requestId);
      sessionStorage.removeItem(storageKey);
      change(key, (s) => ({
        saving: false,
        draft: s.draft === text ? "" : s.draft,
        feedback: "Reply submitted.",
        submitted: text,
      }));
    } catch (e) {
      change(key, {
        saving: false,
        feedback: e.message + " Your draft is available to retry.",
      });
    }
  }
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <Layers3 />
          Ticket Desk
        </div>
        <div className="header-right">
          <button className="primary" onClick={()=>setCreating(true)}>New ticket</button>
          <span>{api.demo ? "Demo workspace" : "Live workspace"}</span>
          <div className="avatar">AP</div>
        </div>
      </header>
      <main className="desk">
        {creating && <NewTicket onClose={()=>setCreating(false)} onCreated={ticket=>{
          setQueue(rows=>[ticket,...rows.filter(row=>row.id !== ticket.id)]);
          change(ticket.id,{ticket});
          select(ticket.id);
          if (!api.demo) history.replaceState(null, "", "?ticket=" + encodeURIComponent(ticket.id));
          setCreating(false);
        }}/>}
        <nav className="panel queue" aria-label="Ticket queue">
          <div>
            <h2>
              Ticket queue <span className="count">{queue.length}</span>
            </h2>
            {!api.demo && (
              <form className="lookup" onSubmit={lookupTicket}>
                <input
                  aria-label="Ticket ID"
                  placeholder="Ticket ID"
                  value={lookup}
                  onChange={(e) => setLookup(e.target.value)}
                />
                <button className="copy">Open</button>
              </form>
            )}
          </div>
          <div className="queue-scroll">
            {loading && <p role="status">Loading queue…</p>}
            {queueError && (
              <p role="status">
                {queueError}
                <button onClick={start}>Retry</button>
              </p>
            )}
            {queue.map((row) => (
              <button
                className="ticket-row"
                key={row.id}
                aria-current={row.id === id}
                onClick={() => open(row.id)}
              >
                <span className="row-id">{row.id}</span>
                <strong>{row.title}</strong>
              </button>
            ))}
          </div>
        </nav>
        <section className="panel workspace" aria-label="Ticket details">
          <div className="detail-scroll">
            {ticket ? (
              <>
                <div className="ticket-meta">
                  {id}
                  <span className="status">{ticket.status}</span>
                </div>
                <h1>{ticket.title}</h1>
                <dl>
                  <div>
                    <dt>Priority</dt>
                    <dd>
                      {classification?.priority ||
                        ticket.priority ||
                        "Awaiting analysis"}
                    </dd>
                  </div>
                  <div>
                    <dt>Category</dt>
                    <dd>
                      {classification?.category ||
                        ticket.category ||
                        "Awaiting analysis"}
                    </dd>
                  </div>
                </dl>
                {classification && <p>{classification.subcategory} · Classifier score {classification.model_score.toFixed(2)}<br/>{classification.priority_reason}</p>}
                <section className="description">
                  <h2>Description</h2>
                  <p>{ticket.description}</p>
                </section>
                {run && !api.demo && <AnalystOutcome key={run.run_id} ticket={ticket} run={run}
                  onDecision={updated => change(updated.id, { ticket: updated })} />}
                {state.submitted && (
                  <section className="description">
                    <h2>Last submitted reply</h2>
                    <small>{id}</small>
                    <p>{state.submitted}</p>
                  </section>
                )}
              </>
            ) : (
              <p role="status">
                {state.detailError ||
                  (id ? "Loading ticket…" : "Create a new ticket or open one by ID.")}
                {state.detailError && (
                  <button onClick={() => loadDetail(id)}>Retry</button>
                )}
              </p>
            )}
          </div>
          <form className="reply-composer" onSubmit={submit}>
            <label htmlFor="reply">Your reply</label>
            <div className="reply-row">
              <textarea
                ref={replyInput}
                id="reply"
                disabled={!ticket || state.saving}
                value={state.draft}
                placeholder="Write your reply…"
                onChange={(e) =>
                  change(id, { draft: e.target.value, feedback: "" })
                }
              />
              <button
                className="primary"
                disabled={
                  !api.canReply ||
                  !ticket ||
                  !state.draft.trim() ||
                  state.saving
                }
              >
                {state.saving ? "Saving…" : "Submit"}
              </button>
            </div>
            <small role="status">
              {state.feedback ||
                (!api.canReply &&
                  "Reply submission is unavailable on this API.")}
            </small>
          </form>
        </section>
        <aside className="panel assistant">
          <h2>
            <Sparkles size={23} /> AI assistant
          </h2>
          <button
            className="primary suggest"
            disabled={!ticket || state.busy}
            onClick={() => ask()}
          >
            <Sparkles size={18} />
            Suggest a solution
          </button>
          <div ref={log} className="chat-log" aria-live="polite">
            {ticket && (
              <div className="user-line">
                <MessageSquareText size={18} />
                <div className="user-bubble">
                  <b>Ticket context · {id}</b>
                  <p>
                    {ticket.description.length > 160
                      ? ticket.description.slice(0, 157) + "…"
                      : ticket.description}
                  </p>
                </div>
              </div>
            )}
            {state.messages.map((m, i) => (
              <Message key={id + i} message={m} copy={copy} />
            ))}
            {state.busy && <p role="status">Checking the ticket…</p>}
            {state.askError && (
              <p role="status">
                {state.askError}
                <button onClick={() => ask(state.retry.question, true)}>
                  Retry
                </button>
              </p>
            )}
          </div>
          <form
            className="follow-up"
            onSubmit={(e) => {
              e.preventDefault();
              if (state.question.trim()) ask(state.question.trim());
            }}
          >
            <input
              aria-label="Ask a follow-up"
              disabled={!ticket || !api.canReply}
              placeholder={
                api.canReply
                  ? "Ask a follow-up…"
                  : "Chat unavailable on this API"
              }
              value={state.question}
              onChange={(e) => change(id, { question: e.target.value })}
            />
            <button
              aria-label="Send follow-up"
              disabled={
                !ticket || !api.canReply || state.busy || !state.question.trim()
              }
            >
              <ArrowUp size={19} />
            </button>
          </form>
        </aside>
      </main>
    </div>
  );
}
