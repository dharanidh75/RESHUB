import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { v4 as uuid } from "uuid";
import { api } from "./api";
import "./PlanPanel.css";

function Step({ step }) {
  if (step.tool === "folder") return <>Create folder <strong>{step.name}</strong></>;
  if (step.tool === "pdf") return <>Export this roadmap as PDF</>;
  if (step.tool === "note") return <details><summary>Note · {step.title}</summary><p>{step.content}</p></details>;
  return <details><summary>{step.items.length} tasks · {step.items[0]}</summary>
    <ul>{step.items.map(name => <li key={name}>{name}</li>)}</ul></details>;
}

export default function PlanPanel({ initial, folderId = null, onClose, onChange }) {
  const dialog = useRef(null);
  const stop = useRef(false);
  const key = useRef(null);
  const [goal, setGoal] = useState(initial);
  const [recent, setRecent] = useState([]);
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const modal = dialog.current;
    modal.showModal();
    let active = true;
    stop.current = false;
    api.plans(folderId).then(rows => { if (active) setRecent(rows); })
      .catch(err => { if (active) setError(err.message); });
    return () => { active = false; stop.current = true; modal.close(); };
  }, [folderId]);

  async function perform(label, work) {
    setBusy(label);
    setError("");
    try { await work(); }
    catch (err) { setError(err.message); }
    finally { setBusy(""); }
  }

  function preview() {
    key.current ??= uuid();
    perform("Preparing preview…", async () => {
      setPlan(await api.proposePlan({ request_id: key.current, goal: goal.trim(), folder_id: folderId }));
    });
  }

  function run() {
    stop.current = false;
    perform("Executing…", async () => {
      let next = plan;
      try {
        do {
          const previous = next.position;
          next = await api.advancePlan(next.id, previous);
          if (stop.current) break;
          setPlan(next);
          if (next.position <= previous) break;
        } while (next.state === "running");
      } finally { onChange(); }
    });
  }

  function cancel() {
    stop.current = true;
    perform("Cancelling…", async () => {
      setPlan(await api.cancelPlan(plan.id));
      onChange();
    });
  }

  const finished = plan && ["done", "cancelled"].includes(plan.state);
  return createPortal(<dialog className="agent-plan" ref={dialog} aria-labelledby="plan-title"
    onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}>
    <header><h2 id="plan-title">Project plan</h2>
      <button disabled={!!busy} onClick={onClose} aria-label="Close plan">×</button></header>
    {!plan ? <>
      <label>What should ResHub create?
        <textarea value={goal} maxLength={3000} disabled={!!busy}
          placeholder="Create a project folder, a 10-day roadmap, 10 tasks per day and a PDF."
          onChange={e => { key.current = null; setGoal(e.target.value); }} />
      </label>
      <button className="primary" disabled={!!busy || !goal.trim()} onClick={preview}>Preview plan</button>
      {recent.length > 0 && <h3>Recent plans</h3>}
      {recent.map(row => <button className="recent" key={row.id} disabled={!!busy}
        onClick={() => perform("Loading…", async () => setPlan(await api.plan(row.id)))}>
        <strong>{row.state}</strong> · {row.goal}</button>)}
    </> : <>
      <p>{plan.goal}</p>
      <div role="status">{plan.state} · {plan.position} of {plan.steps.length} steps complete</div>
      <progress max={plan.steps.length} value={plan.position} />
      <ol>{plan.steps.map((step, i) => <li key={i} className={i < plan.position ? "complete" : ""}>
        {i < plan.position && "✓ "}<Step step={step} /></li>)}</ol>
      {plan.failure && <p role="alert">{plan.failure}</p>}
      {!finished && <>
        <p>Review all steps before confirming. Cancellation keeps completed work and stops after the current step.</p>
        <button className="primary" disabled={!!busy} onClick={run}>
          {plan.position === 0 ? "Confirm and run" : "Resume plan"}</button>
        <button disabled={!!busy && busy !== "Executing…"} onClick={cancel}>Cancel plan</button>
      </>}
      {plan.has_pdf && <button className="primary" disabled={!!busy}
        onClick={() => perform("Downloading…", () => api.downloadPlan(plan.id))}>Download PDF</button>}
    </>}
    {busy && <p role="status">{busy}</p>}
    {error && <p role="alert">{error}</p>}
  </dialog>, document.body);
}
