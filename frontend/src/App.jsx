import { useState, useEffect, useRef, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Route, Routes, Link, useNavigate, Navigate } from "react-router-dom";
import Profile from "./profile";
import ProjectFolder from "./project_folder";
import EditProfile from "./edit_profile";
import Auth from "./auth";
import p_logo from "./assets/profile_logo.png";
import folder_b from "./assets/folder_b.png";
import { api, isLoggedIn, getUsername, clearAuth } from "./api";
import { v4 as uuidv4 } from "uuid";
import "./App.css";
import "./loading.css";

/* ── Toast ───────────────────────────────────────────────────────────────── */
function Toast({ message, type = "success", onDone }) {
  useEffect(() => { const t = setTimeout(onDone, 2600); return () => clearTimeout(t); }, [onDone]);
  return <div className={`toast${type === "error" ? " error" : ""}`}>{message}</div>;
}
function useToast() {
  const [toast, setToast] = useState(null);
  const show = useCallback((message, type = "success") => setToast({ message, type, key: Date.now() }), []);
  const el = toast ? <Toast key={toast.key} message={toast.message} type={toast.type} onDone={() => setToast(null)} /> : null;
  return [el, show];
}

/* ── Modal ───────────────────────────────────────────────────────────────── */
function Modal({ title, onClose, children }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/* ── ConfirmBox ───────────────────────────────────────────────────────────── */
export function ConfirmBox({ question, options, onSelect, onCancel }) {
  return (
    <div className="confirm-box">
      <p className="confirm-question">{question}</p>
      <div className="confirm-options">
        {options.map((opt) => (
          <button key={opt.value} className="confirm-option-btn" onClick={() => onSelect(opt)}>
            {opt.label}
          </button>
        ))}
      </div>
      {onCancel && <button className="confirm-cancel" onClick={onCancel}>Cancel</button>}
    </div>
  );
}

/* ── Protected & Public Route Guards ──────────────────────────────────────── */

// FIXED: Clean redirect route guard. Evaluates status synchronously during render.
function ProtectedRoute({ children }) {
  return isLoggedIn() ? children : <Navigate to="/auth" replace />;
}

// OPTIONAL OPTIMIZATION: If already logged in, bounce them away from /auth straight to home
function PublicRoute({ children }) {
  return !isLoggedIn() ? children : <Navigate to="/" replace />;
}

/* ── App ──────────────────────────────────────────────────────────────────── */
function App() {
  return (
    <Routes>
      {/* Protects the /auth page so logged in users don't accidentally see it again */}
      <Route path="/auth" element={<PublicRoute><Auth /></PublicRoute>} />
      {/* OAuth callback — Auth component reads token from query params and redirects */}
      <Route path="/auth/callback" element={<Auth />} />

      {/* Protected Workspace Layouts */}
      <Route path="/" element={<ProtectedRoute><Home /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
      <Route path="/project_folder/:folderId" element={<ProtectedRoute><ProjectFolder /></ProtectedRoute>} />
      <Route path="/edit_profile" element={<ProtectedRoute><EditProfile /></ProtectedRoute>} />

      {/* Fallback Catch-All Route */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

/* ── Home ─────────────────────────────────────────────────────────────────── */
function Home() {
  const [folders, setFolders] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [folderName, setFolderName] = useState("");
  const [folderDesc, setFolderDesc] = useState("");
  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [toastEl, showToast] = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    api.getFolders().then(setFolders).catch(() => { }).finally(() => setLoading(false));
  }, []);

  const handleAddFolder = async () => {
    if (!folderName.trim()) return;
    setCreating(true);
    try {
      const f = await api.createFolder(folderName.trim(), folderDesc);
      setFolders((p) => [f, ...p]);
      setShowModal(false); setFolderName(""); setFolderDesc("");
      showToast("✅ Folder created!");
    } catch (e) { showToast(e.message, "error"); }
    finally { setCreating(false); }
  };

  const handleDelete = async (e, id) => {
    e.preventDefault(); e.stopPropagation();
    if (!confirm("Delete this folder and all its data?")) return;
    setDeletingId(id);
    try {
      await api.deleteFolder(id);
      setFolders((p) => p.filter((f) => f.id !== id));
      showToast("🗑️ Deleted");
    } catch (e) { showToast(e.message, "error"); }
    finally { setDeletingId(null); }
  };

  const filtered = folders.filter((f) => f.name.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="app">
      {toastEl}
      <div className="nav">
        <motion.img
          src="/favicon.png"
          alt="logo"
          style={{ width: 50, height: 50 }}
        />
        <h1 className="title">ResHub</h1>

        <Link to="/profile" style={{ marginLeft: "auto" }}>
          <div className="profile_logo_wrapper">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="profile_svg">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
              <circle cx="12" cy="7" r="4"></circle>
            </svg>
          </div>
        </Link>
      </div>
      <div className="main-content">
        <div className="folders">
          <div className="searchbar">
            <h1 className="folder_header">FOLDERS</h1>
            <input
              type="text"
              placeholder="Search folders..."
              className="search_bar"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <motion.div
            className="folder_rack"
            variants={{
              hidden: { opacity: 0 },
              show: { opacity: 1, transition: { staggerChildren: 0.1 } }
            }}
            initial="hidden"
            animate="show"
          >
            {loading && [1, 2, 3, 4].map((i) => (
              <motion.div key={i} className="folder_item_wrapper" variants={{ hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0 } }}>
                <div className="skeleton skeleton-folder" />
                <div className="skeleton skeleton-text" />
              </motion.div>
            ))}
            {!loading && filtered.length === 0 && (
              <p style={{ padding: "10px", color: "#777", marginTop: 100 }}>
                {search ? "No folders match." : "No folders yet. Click NEW to create one!"}
              </p>
            )}
            {!loading && filtered.map((folder) => (
              <motion.div
                key={folder.id}
                className={`folder_item_wrapper${deletingId === folder.id ? " deleting" : ""}`}
                variants={{ hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0 } }}
              >
                <Link to={`/project_folder/${folder.id}`} className="folder_item">
                  <AnimatedFolder />
                  <p className="folder_name">{folder.name}</p>
                </Link>
                <button
                  className="folder_delete_btn"
                  onClick={(e) => handleDelete(e, folder.id)}
                  disabled={deletingId === folder.id}
                >
                  {deletingId === folder.id
                    ? <span className="btn-spinner btn-spinner--dark" style={{ width: 10, height: 10 }} />
                    : "✕"}
                </button>
              </motion.div>
            ))}
          </motion.div>
          <button onClick={() => setShowModal(true)} className="new_task_box">
            <div className="new_button">
              <span style={{ fontWeight: "bold" }}>NEW</span>
              <span>✏️</span>
            </div>
          </button>
        </div>

        <div className="chatbot">
          <HomeChatbot folders={folders} setFolders={setFolders} showToast={showToast} />
        </div>
      </div>

      {showModal && (
        <Modal title="Create New Folder" onClose={() => setShowModal(false)}>
          <div className="modal-body">
            <label>Folder Name *</label>
            <input
              autoFocus
              className="modal-input"
              placeholder="e.g. Finance App"
              value={folderName}
              onChange={(e) => setFolderName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleAddFolder()}
            />
            <label>Description (optional)</label>
            <input
              className="modal-input"
              placeholder="Short description..."
              value={folderDesc}
              onChange={(e) => setFolderDesc(e.target.value)}
            />
          </div>
          <div className="modal-footer">
            <button className="modal-cancel" onClick={() => setShowModal(false)}>Cancel</button>
            <button
              className="modal-confirm"
              onClick={handleAddFolder}
              disabled={creating || !folderName.trim()}
            >
              {creating ? <><span className="btn-spinner" />Creating...</> : "Create Folder"}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}

/* ── AnimatedFolder Component ─────────────────────────────────────────────── */
function AnimatedFolder() {
  return (
    <motion.div className="animated-folder" whileHover="hover">
      <div className="folder-back"></div>
      <motion.div
        className="folder-docs"
        variants={{ hover: { y: -18 } }}
        initial={{ y: 0 }}
        transition={{ type: "spring", stiffness: 300, damping: 20 }}
      >
        <div className="doc doc-left">
          <div className="doc-line" />
          <div className="doc-line short" />
        </div>
        <div className="doc doc-center">
          <div className="doc-line" />
          <div className="doc-line" />
          <div className="doc-line short" />
        </div>
        <div className="doc doc-right">
          <div className="doc-line" />
          <div className="doc-line short" />
        </div>
      </motion.div>
      <motion.div
        className="folder-front"
        variants={{ hover: { rotateX: 25 } }}
        initial={{ rotateX: 0 }}
      />
    </motion.div>
  );
}

/* ── HomeChatbot ──────────────────────────────────────────────────────────── */
function HomeChatbot({ folders, setFolders, showToast }) {
  const navigate = useNavigate();

  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([{ role: "bot", text: "👋 Hi! I'm your ResHub assistant. Ask me to open a folder, add tasks, generate documents, or anything else." }]);
  const [chatLoading, setChatLoading] = useState(false);
  const [pendingTask, setPendingTask] = useState(null);
  const [sessionId, setSessionId] = useState(uuidv4());
  const [showHistory, setShowHistory] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [deletingSession, setDeletingSession] = useState(null);

  const toggleHistory = () => {
    setShowHistory((p) => !p);
  };

  const newConversation = () => {
    setSessionId(uuidv4());
    setMessages([{ role: "bot", text: "👋 Hi! I'm your ResHub assistant. Ask me to open a folder, add tasks, generate documents, or anything else." }]);
    // Refresh history so the old convo appears
    api.getGlobalHistory().then(setSessions).catch(() => {});
  };

  const loadSession = (s) => {
    setSessionId(s.session_id);
    setMessages(s.messages.map((m) => ({ role: m.role, text: m.text })));
    setShowHistory(false);
  };

  const deleteSession = async (e, sid) => {
    e.stopPropagation();
    setDeletingSession(sid);
    await api.deleteGlobalSession(sid).catch(() => {});
    setSessions((p) => p.filter((s) => s.session_id !== sid));
    setDeletingSession(null);
  };

  const chatEndRef = useRef();
  const textareaRef = useRef(null);

  // Pre-fetch history on mount for instant sidebar
  useEffect(() => {
    api.getGlobalHistory().then(setSessions).catch(() => {});
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleFolderSelectForTask = async (opt) => {
    const folderId = opt.value;
    const taskText = pendingTask;
    setPendingTask(null);
    setMessages((p) => p.filter((m) => !m.isConfirm));
    setChatLoading(true);
    try {
      await api.createTask(folderId, taskText);
      const botMsg = { role: "bot", text: `✅ Task **${taskText}** added to **${opt.label}**!` };
      setMessages((p) => [...p, botMsg]);
    } catch (err) {
      setMessages((p) => [...p, { role: "bot", text: "❌ " + err.message }]);
    } finally { setChatLoading(false); }
  };

  const sendMessage = async () => {
    const text = query.trim();
    if (!text || chatLoading) return;

    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    const userMsg = { role: "user", text };
    setMessages((p) => [...p, userMsg]);
    setQuery("");
    setChatLoading(true);

    try {
      const taskKw = ["add task", "create task", "new task", "add todo", "create todo", "add to-do", "add a task"];
      const msgLower = text.toLowerCase();

      if (taskKw.some((k) => msgLower.includes(k))) {
        let taskName = text;
        for (const k of taskKw) {
          taskName = taskName.replace(new RegExp(k, "i"), "").trim();
        }
        taskName = taskName.replace(/^(for|to|a|an|the)\s+/i, "").trim() || text;

        setPendingTask(taskName);
        const confirmMsg = {
          role: "bot",
          text: `Which project folder should I add **"${taskName}"** to?`,
          isConfirm: true,
          confirmOptions: folders.map((f) => ({ label: f.name, value: f.id })),
        };
        setMessages((p) => [...p, confirmMsg]);
        setChatLoading(false);
        return;
      }

      let started = false;
      await api.globalChat(
        text,
        sessionId,
        (chunk) => {
          if (!started) {
            started = true;
            setChatLoading(false);
            setMessages((p) => [...p, { role: "bot", text: chunk }]);
          } else {
            setMessages((p) => {
              const next = [...p];
              const last = next[next.length - 1];
              if (last && last.role === "bot") {
                next[next.length - 1] = { ...last, text: last.text + chunk };
              }
              return next;
            });
          }
        },
        (res) => {
          setChatLoading(false);
          setMessages((p) => {
            const next = [...p];
            const last = next[next.length - 1];
            if (last && last.role === "bot") {
              next[next.length - 1] = { ...last, text: res.answer };
              const updatedLast = next[next.length - 1];
              if (res.intent === "document_agent" && res.doc_pending) {
                updatedLast.isDocConfirm = true;
                updatedLast.folderId = res.folder_id;
                updatedLast.fmt = res.fmt;
              }
            }
            return next;
          });

          if (res.intent === "navigate_folder" && res.folder_id) {
            setTimeout(() => navigate(`/project_folder/${res.folder_id}`), 800);
          }
          if (res.intent === "folder_agent" || res.intent === "tool_call") {
            api.getFolders().then(setFolders).catch(() => { });
          }
        }
      );
    } catch (err) {
      setMessages((p) => [...p, { role: "bot", text: "⚠️ " + err.message }]);
      setChatLoading(false);
    }
  };

  const handleDocDownload = async (folderId, fmt) => {
    try {
      setMessages((p) => [...p, { role: "bot", text: `⏳ Generating ${fmt.toUpperCase()}...` }]);
      const blob = await api.downloadDocument(folderId, fmt);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `document.${fmt}`; a.click();
      URL.revokeObjectURL(url);
      setMessages((p) => [...p.slice(0, -1), { role: "bot", text: `✅ ${fmt.toUpperCase()} downloaded!` }]);
    } catch (err) {
      setMessages((p) => [...p.slice(0, -1), { role: "bot", text: "❌ " + err.message }]);
    }
  };

  return (
    <div className="chatbot-inner" style={{ position: "relative", display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="chatbot-topbar">
        <div style={{ display: "flex", gap: 8 }}>
          <button 
            className="chatbot-icon-btn" 
            onClick={toggleHistory}
            title="Toggle History Sidebar"
            style={{ fontSize: "20px", marginRight: "5px" }}
          >
            ☰
          </button>
          <span style={{ fontWeight: 500, fontSize: 19 }}>ResHub Assistant</span>
        </div>
      </div>
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        {showHistory && (
          <div className="history-sidebar">
            <button className="history-new-btn" onClick={newConversation}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
              New Chat
            </button>
            <p className="history-label">Recent</p>
            {sessions.length === 0 && (
              <p className="history-empty">No conversations yet.</p>
            )}
            <div className="history-list">
              {sessions.map((s) => {
                const firstUserMsg = s.messages.find(m => m.role === "user");
                const title = firstUserMsg ? firstUserMsg.text.slice(0, 40) : "Conversation";
                const isDeleting = deletingSession === s.session_id;
                return (
                  <div
                    key={s.session_id}
                    className={`history-card${s.session_id === sessionId ? " active" : ""}${isDeleting ? " deleting" : ""}`}
                    onClick={() => !isDeleting && loadSession(s)}
                  >
                    <span className="history-card-icon">💬</span>
                    <span className="history-card-title">{title}</span>
                    <button
                      className="history-card-delete"
                      onClick={(e) => deleteSession(e, s.session_id)}
                      disabled={isDeleting}
                    >
                      {isDeleting
                        ? <span className="btn-spinner btn-spinner--dark" style={{ width: 12, height: 12 }} />
                        : <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
                      }
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        )}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
          <div className="chat-messages">
            <AnimatePresence>
              {messages.map((m, i) => (
                <motion.div
                  key={i}
                  className={`chat-bubble ${m.role}`}
                  initial={{ opacity: 0, scale: 0.8, y: 10, originX: m.role === 'bot' ? 0 : 1 }}
                  animate={{ opacity: 1, scale: 1, y: 0 }}
                  transition={{ type: "spring", stiffness: 200, damping: 15 }}
                >
                  <div className="bubble-text">{m.text}</div>
                  {m.isConfirm && m.confirmOptions && (
                    <ConfirmBox
                      question="Select a folder:"
                      options={m.confirmOptions}
                      onSelect={handleFolderSelectForTask}
                      onCancel={() => {
                        setPendingTask(null);
                        setMessages((p) => p.filter((_, j) => j !== i));
                      }}
                    />
                  )}
                  {m.isDocConfirm && (
                    <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                      <button className="confirm-option-btn" onClick={() => handleDocDownload(m.folderId, "pdf")}>📄 PDF</button>
                      <button className="confirm-option-btn" onClick={() => handleDocDownload(m.folderId, "docx")}>📝 DOCX</button>
                    </div>
                  )}
                </motion.div>
              ))}
            </AnimatePresence>
            {chatLoading && (
              <div className="chat-bubble bot">
                <div className="bubble-text">
                  <div className="typing-dots"><span /><span /><span /></div>
                </div>
              </div>
            )}
            <div ref={chatEndRef} />
          </div>
          <div className="chat_input_wrapper">
            <textarea
              ref={textareaRef}
              className="query_box"
              placeholder="Open a folder, add tasks, generate documents..."
              value={query}
              rows={1}
              onChange={(e) => {
                setQuery(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = Math.min(e.target.scrollHeight, 140) + "px";
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  sendMessage();
                }
              }}
            />
            <div className="chat_toolbar">
              <div />
              <button className="send_btnf" onClick={sendMessage} disabled={chatLoading || !query.trim()}>
                {chatLoading ? "..." : ""}
                {!chatLoading && (
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="12" y1="19" x2="12" y2="5" /><polyline points="5 12 12 5 19 12" />
                  </svg>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;