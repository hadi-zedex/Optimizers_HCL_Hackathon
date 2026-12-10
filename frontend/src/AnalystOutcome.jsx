import React, { useState } from "react";
import { auditUrl, recordOutcome } from "./ticketApi";

export default function AnalystOutcome({ ticket, run, onDecision }) {
  const [actor, setActor] = useState("");
  const [note, setNote] = useState("");
  const [rating, setRating] = useState("useful");
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const steps = (run.suggestions || []).flatMap(suggestion =>
    suggestion.steps.map(step => ({ suggestion, step })));
  const selected = steps[index];
  const closed = ticket.status === "resolved";
  async function save(kind) {
    setBusy(true);
    setMessage("");
    const body = { actor_label: actor.trim() };
    const ticketPath = "/tickets/" + encodeURIComponent(ticket.id);
    try {
      if (kind === "feedback") {
        await recordOutcome("/runs/" + encodeURIComponent(run.run_id) + "/feedback", {
          ...body, target_type: "suggestion", target_id: selected.suggestion.suggestion_id,
          label: rating, note: note.trim() || null,
        });
        setMessage("Feedback saved.");
      } else if (kind === "action") {
        await recordOutcome(ticketPath + "/actions", {
          ...body, description: selected.step.instruction, outcome: note.trim(),
          run_id: run.run_id, suggestion_id: selected.suggestion.suggestion_id, step_id: selected.step.step_id,
        });
        setMessage("Attempt recorded.");
      } else {
        const updated = await recordOutcome(ticketPath + "/resolution", {
          ...body, decision: kind, note: note.trim() || null,
        });
        onDecision({ ...updated, id: updated.ticket_id });
        setMessage(kind === "resolved" ? "Resolution confirmed." : "Handoff recorded.");
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }
  return <section className="outcome">
    <h2>Analyst outcome</h2>
    <a href={auditUrl(run.run_id)} target="_blank" rel="noreferrer">View run audit</a>
    <fieldset disabled={busy}>
      <label>Analyst label<input value={actor} maxLength={100} onChange={e => setActor(e.target.value)} /></label>
      <label>Observed outcome or note<textarea value={note} maxLength={2000} onChange={e => setNote(e.target.value)} /></label>
      {selected && <>
        {steps.length > 1 && <label>Attempted step<select value={index} onChange={e => setIndex(Number(e.target.value))}>
          {steps.map(({ step }, i) => <option key={step.step_id} value={i}>{step.instruction}</option>)}
        </select></label>}
        <label>Recommendation rating<select value={rating} onChange={e => setRating(e.target.value)}>
          <option value="useful">Useful</option><option value="incorrect">Incorrect</option><option value="unresolved">Unresolved</option>
        </select></label>
        <button className="copy" disabled={!actor.trim()} onClick={() => save("feedback")}>Save feedback</button>
        <button className="copy" disabled={closed || !actor.trim() || !note.trim()} onClick={() => save("action")}>Record attempted step</button>
      </>}
      <button className="copy" disabled={closed || !actor.trim()} onClick={() => save("unresolved")}>Mark unresolved</button>
      <button className="primary" disabled={closed || !actor.trim()} onClick={() => save("resolved")}>Confirm resolution</button>
    </fieldset>
    <small role="status">{message}</small>
  </section>;
}
