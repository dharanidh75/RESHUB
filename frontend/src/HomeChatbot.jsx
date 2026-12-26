import ConversationDrawer from "./ConversationDrawer";
import { useConversation } from "./useConversation";
import { useExport } from "./useExport";
import DocumentPreview from "./DocumentPreview";
import { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { motion as Motion, AnimatePresence } from "framer-motion";
import { api } from "./api";
import PlanPanel from "./PlanPanel";

function ConfirmBox({ question, options, onSelect, onCancel }) {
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

export default function HomeChatbot({ folders, setFolders }) {
  const navigate = useNavigate();

  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([{ role: "bot", text: "👋 Hi! I'm your ResHub assistant. Ask me to open a folder, add tasks, generate documents, or anything else." }]);
  const [planGoal, setPlanGoal] = useState(null);
  const [pendingTask, setPendingTask] = useState(null);
  const exporter = useExport();
  const conversation = useConversation(null, setMessages);
  const { chatLoading, setChatLoading, toggleHistory } = conversation;
  const chatEndRef = useRef();
  const textareaRef = useRef(null);



  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "auto" });
  }, [messages]);

  const handleFolderSelectForTask = async (opt) => {
    const folderId = opt.value;
    const taskText = pendingTask;
    setPendingTask(null);
    setMessages((p) => p.filter((m) => !m.isConfirm));
    conversation.begin();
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
    if (/^\/plan\b/i.test(text) || /\b(create|make|build|add|generate)\b.*\b(roadmap|\d+\s+(?:tasks|todos|to-dos))\b/is.test(text)) {
      setPlanGoal(text.replace(/^\/plan\b/i, "").trim());
      return;
    }

    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    const userMsg = { role: "user", text };
    setMessages((p) => [...p, userMsg]);
    setQuery("");
    conversation.begin();

    try {
      const taskKw = ["add task", "create task", "new task", "add todo", "create todo", "add to-do", "add a task"];
      const msgLower = text.toLowerCase();

      if (!/\bfolder\b/.test(msgLower) && taskKw.some(k => msgLower.startsWith(k))) {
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

      await conversation.stream(text, res => {
          if (res.intent === "navigate_folder" && res.folder_id) {
            setTimeout(() => navigate(`/project_folder/${res.folder_id}`), 800);
          }
          if (["folder_agent", "tool_call", "workspace_batch"].includes(res.intent)) {
            api.getFolders().then(setFolders).catch(() => { });
          }
      });
    } catch (err) {
      setMessages((p) => [...p, { role: "bot", text: "⚠️ " + err.message }]);
      setChatLoading(false);
    }
  };

  const handleDocDownload = exporter.generate;

  return (
    <div className="chatbot-inner" style={{ position: "relative", display: "flex", flexDirection: "column", height: "100%" }}>
      <div className="chatbot-topbar">
        <div style={{ display: "flex", gap: 8 }}>
          <button
            className="chatbot-icon-btn"
            onClick={toggleHistory}
            aria-label="Chat history" aria-expanded={conversation.showHistory}
            style={{ fontSize: "20px", marginRight: "5px" }}
          >
            ☰
          </button>
          <span style={{ fontWeight: 500, fontSize: 19 }}>ResHub Assistant</span>
        </div>
      </div>
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        <ConversationDrawer conversation={conversation} />
          <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
          <div className="chat-messages" role="log" aria-label="Conversation" aria-busy={chatLoading}>
            <AnimatePresence>
              {messages.map((m, i) => (
                <Motion.div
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
                </Motion.div>
              ))}
            </AnimatePresence>
            {conversation.status && <p className="rh-status" role="status">{conversation.status}</p>}
            {conversation.error && <p className="rh-error" role="alert">{conversation.error}</p>}
            <DocumentPreview exporter={exporter} />
            <div ref={chatEndRef} />
          </div>
          <button className="plan-open" disabled={chatLoading} onClick={() => setPlanGoal(query)}>Project plans</button>
            {planGoal !== null && <PlanPanel initial={planGoal} onClose={() => setPlanGoal(null)}
              onChange={() => api.getFolders().then(setFolders).catch(console.error)} />}
            <div className="chat_input_wrapper">
            <textarea
              ref={textareaRef} aria-label="Message ResHub"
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
              <button className="send_btnf" aria-label="Send message" onClick={sendMessage} disabled={chatLoading || !query.trim()}>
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

