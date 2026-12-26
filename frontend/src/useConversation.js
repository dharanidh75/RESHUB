import { useEffect, useRef, useState } from "react";
import { v4 as uuid } from "uuid";
import { api } from "./api";

export function useConversation(folderId, setMessages) {
  const [sessionId, setSessionId] = useState(uuid);
  const [showHistory, setShowHistory] = useState(false);
  const [revision, revise] = useState(0);
  const [deleting, setDeleting] = useState(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const request = useRef(0);
  const controller = useRef(null);
  const toggleHistory = () => setShowHistory(open => !open);

  useEffect(() => {
    function shortcut(event) {
      if (event.key === "Escape") setShowHistory(false);
      if (event.ctrlKey && event.key === "b" && !event.target.closest("input,textarea,[contenteditable]")) {
        event.preventDefault();
        toggleHistory();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => {
      window.removeEventListener("keydown", shortcut);
      controller.current?.abort();
    };
  }, [folderId]);

  function newConversation() {
    if (loading) return;
    request.current++;
    setError(""); setStatus("");
    setSessionId(uuid());
    setShowHistory(false);
    setMessages([{ role: "bot", text: "New conversation. How can I help?" }]);
    revise(n => n + 1);
  }

  async function load(row) {
    if (loading || deleting) return;
    const id = ++request.current;
    setError("");
    setStatus("Opening conversation…");
    try {
      const messages = row.messages ?? await api.getChatSession(folderId, row.session_id);
      if (id !== request.current) return;
      setSessionId(row.session_id);
      setMessages(messages.map(m => ({ role: m.role === "assistant" ? "bot" : m.role, text: m.text })));
      setShowHistory(false);
    } catch (err) {
      if (id === request.current) setError(err.message);
    } finally {
      if (id === request.current) setStatus("");
    }
  }

  async function remove(event, sid) {
    event.stopPropagation();
    if (loading || deleting || !window.confirm("Delete this conversation?")) return;
    request.current++;
    setStatus("");
    setDeleting(sid);
    try {
      if (folderId) await api.deleteFolderSession(folderId, sid);
      else await api.deleteGlobalSession(sid);
      if (sessionId === sid) newConversation();
      else revise(n => n + 1);
    } catch (err) { setError(err.message); }
    finally { setDeleting(null); }
  }

  function begin() {
    request.current++;
    setLoading(true);
    setError("");
    setStatus("Processing request…");
  }

  async function stream(text, onResult) {
    const abort = new AbortController();
    controller.current = abort;
    let started = false, frame, latest;
    function write(value, extra = {}) {
      const append = !started;
      started = true;
      const message = { role: "bot", text: value, ...extra };
      setMessages(prev => append ? [...prev, message] : [...prev.slice(0, -1), message]);
    }
    function chunk(value) {
      latest = value;
      if (frame != null) return;
      frame = requestAnimationFrame(() => {
        frame = null;
        if (abort.signal.aborted) return;
        setStatus("Writing reply…");
        write(latest);
      });
    }
    function finish(result) {
      if (abort.signal.aborted) return;
      cancelAnimationFrame(frame);
      write(result.answer ?? latest, {
        showCopy: result.intent !== "error",
        isDocConfirm: result.intent === "document_agent" && result.doc_pending,
        folderId: result.folder_id ?? folderId, fmt: result.fmt,
      });
      if (result.intent !== "error" && result.saved === false) setError("Reply received, but history could not be saved.");
      if (result.saved) revise(n => n + 1);
      onResult(result);
    }
    try {
      const args = [text, sessionId, chunk, finish, setStatus, abort.signal];
      if (folderId) await api.chat(folderId, ...args);
      else await api.globalChat(...args);
    } catch (err) {
      if (!abort.signal.aborted) setError(err.message);
    } finally {
      cancelAnimationFrame(frame);
      controller.current = null;
      setLoading(false);
      setStatus("");
    }
  }
  return {
    showHistory, toggleHistory, newConversation, begin, stream, status, error,
    chatLoading: loading || !!deleting, setChatLoading: value => { setLoading(value); if (!value) setStatus(""); },
    history: { folderId, active: sessionId, deleting, revision, onLoad: load, onDelete: remove, locked: loading },
  };
}
