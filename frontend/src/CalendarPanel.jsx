import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "./api";
import { deviceZone, localInput, tomorrow, move, range, dayRows } from "./calendarDates";
import "./CalendarPanel.css";

const time = value => new Date(value).toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"});

function Booking({ task, folderId, close, refresh }) {
  const [repeat, setRepeat] = useState("once");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const start = task.start ? new Date(task.start) : null;
  const minutes = start ? (new Date(task.end) - start) / 60000 : 30;
  const reminder = task.reminder ? (start - new Date(task.reminder)) / 60000 : 15;

  async function save(event, clear = false) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget.form || event.currentTarget);
    setBusy(true);
    try {
      if (clear) await api.clearSlot(folderId, task.id);
      else await api.book(folderId, task.id, {
        start: fields.get("start"), zone: fields.get("zone"), kind: fields.get("kind"),
        minutes: Number(fields.get("minutes")), repeat, count: repeat === "once" ? 1 : Number(fields.get("count")),
        reminder: fields.get("reminder") === "" ? null : Number(fields.get("reminder")),
      });
      refresh();
      close();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <form onSubmit={save}>
    <h3>{task.text}</h3>
    <div className="slot-fields">
      <label>Start<input required name="start" type="datetime-local" defaultValue={start ? localInput(start) : tomorrow()} /></label>
      <label>Time zone<input required name="zone" defaultValue={deviceZone} /></label>
      <label>Type<select name="kind" defaultValue={task.kind === "deadline" ? "task" : task.kind}>
        <option value="task">Task</option><option value="study">Study session</option><option value="milestone">Milestone</option>
      </select></label>
      <label>Duration in minutes<input name="minutes" type="number" required min="5" max="720" defaultValue={minutes} /></label>
      <label>Repeat<select value={repeat} disabled={task.recurring} onChange={e => setRepeat(e.target.value)}>
        {["once","daily","weekly","monthly"].map(r => <option key={r}>{r}</option>)}
      </select></label>
      {repeat !== "once" && <label>Occurrences including first<input name="count" required type="number" min="2" max="52" defaultValue="3" /></label>}
      <label>Remind minutes before<input type="number" name="reminder" min="0" max="10080" placeholder="Off"
        defaultValue={start && !task.reminder ? "" : reminder} /></label>
    </div>
    <p>The end time becomes the deadline. Reminders appear while ResHub is open.
      {task.recurring && " Editing this occurrence only."}</p>
    {error && <p role="alert">{error}</p>}
    <button className="selected" disabled={busy}>Save schedule</button>
    {(task.end || task.deadline) && <button type="button" disabled={busy} onClick={e => save(e, true)}>Clear date</button>}
    <button type="button" disabled={busy} onClick={close}>Back</button>
  </form>;
}

export default function CalendarPanel({ folderId = null, tasks = [], onRefresh }) {
  const ref = useRef(null);
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState(() => new Date());
  const [mode, setMode] = useState("Week");
  const [rows, setRows] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [editing, edit] = useState(null);
  const [revision, bump] = useState(0);
  const [error, setError] = useState("");
  const [start, end] = range(date, mode);
  const from = start.toISOString(), to = end.toISOString();
  const [loaded, setLoaded] = useState("");
  const rangeKey = [from, to, folderId, revision].join("/");
  const loading = loaded !== rangeKey;
  const visible = loading ? [] : rows;
  const selected = dayRows(visible, date);

  useEffect(() => {
    let active = true;
    const poll = () => api.reminders().then(data => { if (active) setAlerts(data); })
      .catch(() => { if (active) setAlerts([]); });
    poll();
    const timer = setInterval(poll, 60000);
    return () => { active = false; clearInterval(timer); };
  }, [revision]);

  useEffect(() => {
    if (!open) return;
    let active = true;
    api.calendar(from, to, folderId).then(data => {
      if (active) { setLoaded(rangeKey); setRows(data); setError(""); }
    }).catch(err => { if (active) { setLoaded(rangeKey); setRows([]); setError(err.message); } });
    return () => { active = false; };
  }, [open, from, to, folderId, revision, rangeKey]);

  function shift(n) {
    setDate(mode === "Month" ? new Date(date.getFullYear(), date.getMonth()+n, 1)
      : move(date, mode === "Week" ? 7*n : n));
  }
  function refresh() { bump(v => v + 1); onRefresh?.(); }
  function show() { setOpen(true); ref.current.showModal(); }
  function pick(id) {
    const item = tasks.find(t => t.id === Number(id));
    if (!item) return;
    if (item.deadline) {
      const due = new Date(item.deadline.replace(" ", "T") + "Z");
      setDate(due);
      const [a, b] = range(due, "Day");
      api.calendar(a.toISOString(), b.toISOString(), folderId).then(data =>
        edit(data.find(t => t.id === item.id) || item)).catch(err => setError(err.message));
    } else edit(item);
  }

  return <>
    <button className="calendar-launch" onClick={show}>Calendar {alerts.length > 0 && <b>{alerts.length}</b>}</button>
    {alerts.length > 0 && <button role="status" className="calendar-alert" onClick={show}>
      {time(alerts[0].start)} · {alerts[0].text}</button>}
    {createPortal(<dialog className="calendar-panel" ref={ref} aria-label="Task calendar"
      onClose={() => { setOpen(false); edit(null); }}>
      <header><h2>Calendar</h2><button aria-label="Close calendar" onClick={() => ref.current.close()}>×</button></header>
      {editing ? <Booking task={editing} folderId={editing.folder_id || folderId}
        close={() => edit(null)} refresh={refresh} /> : <>
        <div className="calendar-controls">
          {["Day","Week","Month"].map(v => <button key={v} aria-pressed={v === mode} className={v===mode ? "selected" : ""}
            onClick={() => setMode(v)}>{v}</button>)}
          <button onClick={() => setDate(new Date())}>Today</button>
          <button aria-label="Previous" onClick={() => shift(-1)}>‹</button>
          <input aria-label="Calendar date" type="date" value={localInput(date).slice(0,10)} onChange={e => {
            if (e.target.value) setDate(new Date(e.target.value+"T12:00"));
          }} />
          <button aria-label="Next" onClick={() => shift(1)}>›</button>
        </div>
        <p>{deviceZone} · {folderId ? "Current project" : "All projects"}</p>
        {loading && <p role="status">Loading schedule…</p>}
        {!loading && error && <p role="alert">{error} <button className="rh-retry" onClick={refresh}>Retry</button></p>}
        {mode !== "Day" && <div className="calendar-grid">
          {["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map(label => <strong key={label}>{label}</strong>)}
          {Array.from({length:mode==="Month"?42:7}, (_,i) => {
            const d = move(start, i);
            const count = dayRows(visible,d).length;
            return <button key={i} onClick={() => setDate(d)} aria-label={d.toDateString() + ", " + count + " scheduled"} aria-pressed={d.toDateString() === date.toDateString()}
              className={d.toDateString()===date.toDateString()?"selected":d.getMonth()!==date.getMonth()?"muted":""}>
              {d.getDate()}<small>{count || "·"}</small></button>;
          })}
        </div>}
        <h3>{date.toDateString()}</h3>
        {folderId && <select aria-label="Schedule a task" value="" onChange={e => pick(e.target.value)}>
          <option value="">Schedule a task…</option>
          {tasks.filter(t => !t.completed).map(t => <option value={t.id} key={t.id}>{t.text}</option>)}
        </select>}
        {!loading && !error && !selected.length && <p>No dates for this day.</p>}
        {selected.map(t => <button className="calendar-row" key={t.id} disabled={t.completed}
          onClick={() => edit(t)}>
          <strong>{t.start && time(t.start)+" – "}{time(t.end)} · {t.kind} {t.completed && "✓"}</strong>
          <span>{t.text}</span><small>{t.project}{t.recurring && " · recurring"}</small>
        </button>)}
        {!!alerts.length && <details><summary>Reminders across projects ({alerts.length})</summary>
          {alerts.map(t => <p key={t.id}>{t.project} · {t.text} · {new Date(t.start).toLocaleString()}</p>)}</details>}
      </>}
    </dialog>,document.body)}
  </>;
}
