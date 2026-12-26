import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

const pageSize = 20;

export default function HistoryList({ folderId, active, deleting, onLoad, onDelete, revision, locked }) {
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState([]);
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const sequence = useRef(0);

  const fetchPage = useCallback(async (before) => {
    const id = ++sequence.current;
    setBusy(true);
    setError("");
    try {
      const data = await api.historyPage(folderId, query.trim(), before, pageSize + 1);
      if (id !== sequence.current) return;
      setRows(old => [...(before ? old : []), ...data.slice(0, pageSize)]);
      setMore(data.length > pageSize);
    } catch (err) {
      if (id === sequence.current) setError(err.message);
    } finally {
      if (id === sequence.current) setBusy(false);
    }
  }, [folderId, query]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setRows([]);
      setMore(false);
      fetchPage();
    }, query ? 250 : 0);
    return () => {
      clearTimeout(timer);
      sequence.current += 1;
    };
  }, [fetchPage, query, revision, refresh]);

  async function edit(row, title) {
    const next = window.prompt("Conversation title", title)?.trim();
    if (!next || next === title) return;
    try {
      await api.renameConversation(folderId, row.session_id, next);
      setRefresh(n => n + 1);
    } catch (err) { setError(err.message); }
  }

  async function inspect(row) {
    try {
      const { summary } = await api.conversationMemory(folderId, row.session_id);
      if (!summary) return window.alert("No summary saved yet.");
      if (window.confirm(summary + "\n\nClear this summary? Messages will be kept.")) {
        await api.clearMemory(folderId, row.session_id);
      }
    } catch (err) { setError(err.message); }
  }

  return <>
    <input type="search" aria-label="Search conversations" placeholder="Search conversations"
      maxLength={200} value={query} onChange={e => setQuery(e.target.value)}
      style={{ border: "1px solid #8886", borderRadius: 8, padding: 8, margin: 8, minWidth: 0,
               background: "transparent", color: "inherit" }} />
    <div className="history-list">
      {rows.map(row => {
        const sid = row.session_id;
        const title = row.session_title || row.preview || "Conversation";
        return <div key={sid} className={`history-card${sid === active ? " active" : ""}`}>
          <button type="button" aria-current={active === sid ? "true" : undefined} className="history-card-title" disabled={locked || !!deleting}
            style={{ background: "none", border: 0, textAlign: "left", color: "inherit", cursor: "pointer" }}
            onClick={() => onLoad(row)} title={title}>{title}</button>
          <button type="button" title="Rename" aria-label={`Rename ${title}`} onClick={() => edit(row, title)}>✎</button>
          <button type="button" title="View or clear memory" aria-label={`Memory for ${title}`} onClick={() => inspect(row)}>ⓘ</button>
          <button type="button" title="Delete" aria-label={`Delete ${title}`} disabled={locked || !!deleting}
            onClick={e => onDelete(e, sid)}>×</button>
        </div>;
      })}
      {error && <p role="alert">{error} <button onClick={() => setRefresh(n => n + 1)}>Reload</button></p>}
      {busy && <p role="status">Loading…</p>}
      {!busy && !error && !rows.length && <p className="history-empty">No conversations found.</p>}
      {more && !busy && <button className="history-new-btn" onClick={() => fetchPage(rows.at(-1).cursor)}>Load older chats</button>}
    </div>
  </>;
}
