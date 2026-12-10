import { tickets, procedures } from "./demo";

const base = (import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? "/api/v1" : "")).replace(/\/+$/, "");
export const demo = !base;
export const extensions =
  !demo && import.meta.env.VITE_DESK_EXTENSIONS === "true";
export const canReply = demo || extensions;
const pathFor = (id) => "/tickets/" + encodeURIComponent(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const enteredTicketsKey = "ticket-desk.demo.tickets";
const enteredTickets = () => JSON.parse(localStorage.getItem(enteredTicketsKey) || "[]");
const liveTicketsKey = "ticket-desk.live.tickets." + base;
const savedLiveTickets = () => JSON.parse(localStorage.getItem(liveTicketsKey) || "[]");
function rememberLiveTicket(ticket) {
  const rows = savedLiveTickets().filter((row) => row.id !== ticket.id);
  localStorage.setItem(liveTicketsKey, JSON.stringify([{ id: ticket.id, title: ticket.title }, ...rows].slice(0, 25)));
}

export async function createTicket(payload, key) {
  if (demo) {
    const saved = enteredTickets();
    const existing = saved.find(ticket => ticket.requestKey === key);
    if (existing) return existing;
    const ticket = { ...payload, id: "IT-" + crypto.randomUUID().slice(0, 8), status: "Open", priority: "Awaiting analysis", category: "Unclassified", requestKey: key };
    localStorage.setItem(enteredTicketsKey, JSON.stringify([...saved, ticket]));
    return ticket;
  }
  const accepted = await post("/tickets", payload, key);
  const ticket = await getTicket(accepted.ticket_id);
  rememberLiveTicket(ticket);
  return ticket;
}

async function request(path, options = {}) {
  const response = await fetch(base + path, {
    ...options,
    signal: AbortSignal.timeout(30000),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(
      data?.error?.message || "Request failed (" + response.status + ").",
    );
  if (!data) throw new Error("The server returned an empty response.");
  return data;
}

function post(path, payload, key) {
  return request(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": key,
    },
    body: JSON.stringify(payload),
  });
}

export async function listTickets() {
  if (demo) return [...enteredTickets(), ...tickets];
  if (extensions) return (await request("/tickets?limit=20")).items;
  const items = (await request("/tickets?limit=50")).items || [];
  const id = new URLSearchParams(location.search).get("ticket");
  if (!id || items.some((row) => row.id === id)) return items;
  return [{ id, title: id }, ...items];
}

export async function getTicket(id) {
  if (demo) return [...enteredTickets(), ...tickets].find((ticket) => ticket.id === id);
  const value = await request(pathFor(id));
  if (value.ticket_id !== id) throw new Error("The ticket ID did not match.");
  return { ...value, id };
}

export async function analyze(ticket) {
  if (demo) {
    await wait(450);
    const guide = procedures[ticket.id];
    return guide
      ? { kind: "answer", text: guide.answer, source: guide.source }
      : {
          kind: "handoff",
          text: "No reviewed demo procedure covers this ticket. Send the description to the service desk for investigation.",
        };
  }
  let runId = ticket.run_id;
  if (!runId) {
    const started = await post(pathFor(ticket.id) + "/analyze", {}, crypto.randomUUID());
    runId = started.run_id;
    ticket.run_id = runId;
  }
  const runPath = "/runs/" + encodeURIComponent(runId);
  for (let attempt = 0; attempt < 60; attempt++) {
    const run = await request(runPath);
    if (run.ticket_id !== ticket.id || run.run_id !== runId)
      throw new Error("The analysis ID did not match.");
    if (run.status === "recommended") return { kind: "recommendation", run };
    if (run.status === "escalated")
      return {
        kind: "handoff",
        text: [
          run.handoff.reason_code,
          run.handoff.summary,
          ...run.handoff.missing_context,
          run.handoff.routing_suggestion,
        ]
          .filter(Boolean)
          .join("\n"),
        run,
      };
    if (run.status === "failed") throw new Error(run.error.message);
    if (!["queued", "running"].includes(run.status))
      throw new Error("Unknown analysis status.");
    await wait(2000);
  }
  throw new Error("Analysis is still running. Retry to check the same run.");
}

export const acknowledge = (id) =>
  request("/runs/" + encodeURIComponent(id) + "/display", { method: "PUT" });
export const getSource = (id, version) =>
  request(
    "/sources/" +
      encodeURIComponent(id) +
      "?" +
      new URLSearchParams({ index_version: version }),
  );

export const auditUrl = (id) => base + "/runs/" + encodeURIComponent(id) + "/audit";

// Keep the request key across a lost response, including after a page refresh.
export async function recordOutcome(path, body) {
  const storageKey = "ticket-desk.outcome." + base + path;
  const payload = JSON.stringify(body);
  const pending = JSON.parse(sessionStorage.getItem(storageKey) || "null");
  const key = pending?.payload === payload ? pending.key : crypto.randomUUID();
  sessionStorage.setItem(storageKey, JSON.stringify({ payload, key }));
  const receipt = await post(path, body, key);
  sessionStorage.removeItem(storageKey);
  return receipt;
}

export async function followUp(id, question, key) {
  if (demo) {
    await wait(300);
    const guide = procedures[id];
    return guide
      ? { kind: "answer", text: guide.followUp, source: guide.source }
      : {
          kind: "handoff",
          text: "No reviewed demo procedure is available. Contact the service desk.",
        };
  }
  const result = await post(pathFor(id) + "/chat", { question }, key);
  if (result.ticket_id === id) {
    if (
      result.status === "recommendation" &&
      result.reply_text &&
      result.source_label
    )
      return {
        kind: "answer",
        text: result.reply_text,
        source: result.source_label,
      };
    if (result.status === "escalate" && result.reason)
      return { kind: "handoff", text: result.reason };
  }
  throw new Error("The assistant returned an unsupported response.");
}

export async function saveReply(id, text, key) {
  if (!demo) {
    const receipt = await post(
      pathFor(id) + "/replies",
      { text, client_request_id: key },
      key,
    );
    if (receipt.ticket_id !== id || !receipt.reply_id)
      throw new Error("Could not confirm the saved reply.");
    return receipt;
  }
  const name = "ticket-desk.demo.replies";
  const saved = JSON.parse(localStorage.getItem(name) || "[]");
  const existing = saved.find(
    (row) => row.ticket_id === id && row.client_request_id === key,
  );
  if (existing) return existing;
  const receipt = {
    ticket_id: id,
    text,
    client_request_id: key,
    reply_id: crypto.randomUUID(),
    created_at: new Date().toISOString(),
  };
  localStorage.setItem(name, JSON.stringify([...saved, receipt]));
  return receipt;
}
