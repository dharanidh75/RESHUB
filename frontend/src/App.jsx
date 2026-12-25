import { useState, useEffect, useRef, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Route, Routes, Link, useNavigate, Navigate, useLocation } from "react-router-dom";
import Profile from "./profile";
import ProjectFolder from "./project_folder";
import Auth from "./auth";
import Presentation from "./presentation";
import trash_b from "./assets/trash_bin.png";
import { api, isLoggedIn } from "./api";
import { v4 as uuidv4 } from "uuid";
import "./App.css";
import "./loading.css";

/* ── Toast ───────────────────────────────────────────────────────────────── */
function Toast({ message, type = "success", onDone, onUndo }) {
  useEffect(() => { const t = setTimeout(onDone, onUndo ? 6000 : 2600); return () => clearTimeout(t); }, [onDone, onUndo]);
  return (
    <div className={`toast${type === "error" ? " error" : ""}`}>
      <span>{message}</span>
      {onUndo && (
        <button className="toast-undo-btn" onClick={(e) => { e.stopPropagation(); onUndo(); onDone(); }}>
          Undo
        </button>
      )}
    </div>
  );
}
function useToast() {
  const [toast, setToast] = useState(null);
  const show = useCallback((message, type = "success", onUndo = null) => setToast({ message, type, key: Date.now(), onUndo }), []);
  const el = toast ? <Toast key={toast.key} message={toast.message} type={toast.type} onDone={() => setToast(null)} onUndo={toast.onUndo} /> : null;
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

/* ── ConfirmModal ─────────────────────────────────────────────────────────── */
function ConfirmModal({ title, message, confirmLabel = "Delete", expectedText, onConfirm, onCancel }) {
  const [inputText, setInputText] = useState("");
  
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onCancel]);

  const isValid = !expectedText || inputText.trim().toLowerCase() === expectedText.toLowerCase();

  return (
    <div className="modal-backdrop" onClick={onCancel}>
      <div className="confirm-modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="confirm-modal-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="3 6 5 6 21 6" />
            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
            <path d="M10 11v6M14 11v6" />
            <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
          </svg>
        </div>
        <h3 className="confirm-modal-title">{title}</h3>
        <p className="confirm-modal-message">{message}</p>
        
        {expectedText && (
          <div style={{ marginTop: "15px", width: "100%", display: "flex", flexDirection: "column", alignItems: "center" }}>
            <p style={{ fontSize: "0.85rem", color: "#666", marginBottom: "8px" }}>
              Please type <strong>{expectedText}</strong> to confirm.
            </p>
            <input 
              type="text" 
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={expectedText}
              style={{
                width: "90%", padding: "10px", borderRadius: "6px",
                border: "1px solid #ddd", fontSize: "1rem", textAlign: "center",
                outline: "none"
              }}
            />
          </div>
        )}
        
        <div className="confirm-modal-actions" style={{ marginTop: expectedText ? "20px" : "0" }}>
          <button className="confirm-modal-cancel" onClick={onCancel}>Cancel</button>
          <button 
            className="confirm-modal-confirm" 
            onClick={isValid ? onConfirm : undefined}
            style={{ opacity: isValid ? 1 : 0.5, cursor: isValid ? "pointer" : "not-allowed" }}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

/* ── ConfirmBox (legacy export — kept for project_folder.jsx import) ────────── */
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

import { auth } from "./firebase";
import { onAuthStateChanged } from "firebase/auth";

/* ── Protected & Public Route Guards ──────────────────────────────────────── */

function ProtectedRoute({ children, user }) {
  return user ? children : <Navigate to="/auth" replace />;
}

function PublicRoute({ children, user }) {
  return !user ? children : <Navigate to="/" replace />;
}

/* ── App ──────────────────────────────────────────────────────────────────── */
function App() {
  const [user, setUser] = useState(undefined);
  const location = useLocation();

  useEffect(() => {
    try {
      const unsubscribe = onAuthStateChanged(
        auth,
        (currentUser) => {
          setUser(currentUser);
        },
        (error) => {
          console.warn("Firebase auth warning:", error);
          setUser(null);
        }
      );
      // Fallback timer: prevent white screen hanging if Firebase is unconfigured
      const timer = setTimeout(() => {
        setUser((prev) => (prev === undefined ? null : prev));
      }, 1500);

      return () => {
        unsubscribe();
        clearTimeout(timer);
      };
    } catch (e) {
      console.warn("Firebase error:", e);
      setUser(null);
    }
  }, []);

  // Public Presentation Route: Renders instantly without waiting for Auth state
  if (location.pathname === "/presentation") {
    return (
      <Routes>
        <Route path="/presentation" element={<Presentation />} />
      </Routes>
    );
  }

  if (user === undefined) {
    return (
      <div style={{ height: "100vh", display: "flex", justifyContent: "center", alignItems: "center", backgroundColor: "#020617" }}>
        <span className="btn-spinner btn-spinner--dark" style={{ width: 40, height: 40 }} />
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/auth" element={<PublicRoute user={user}><Auth /></PublicRoute>} />
      <Route path="/auth/callback" element={<Navigate to="/" replace />} />

      {/* Protected Workspace Layouts */}
      <Route path="/" element={<ProtectedRoute user={user}><Home /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute user={user}><Profile /></ProtectedRoute>} />
      <Route path="/project_folder/:folderId" element={<ProtectedRoute user={user}><ProjectFolder /></ProtectedRoute>} />

      {/* Interactive Presentation Route */}
      <Route path="/presentation" element={<Presentation />} />

      {/* Fallback Catch-All Route */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

/* ── FlyingClone Component ────────────────────────────────────────────────── */
import { useMemo } from "react";

function FlyingClone({ data, onComplete }) {
  const { name, type, startX, startY, width, height } = data;

  const target = useMemo(() => {
    const targetId = type === "delete" ? "dashboard-trash-bin" : "dashboard-archive-btn";
    const targetEl = document.getElementById(targetId);
    if (targetEl) {
      const r = targetEl.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
    } else {
      return {
        x: window.innerWidth * (type === "delete" ? 0.9 : 0.1),
        y: window.innerHeight * 0.88,
      };
    }
  }, [type]);

  if (!target) return null;

  // Origin: center of the folder card
  const ox = startX + width / 2 - 50;
  const oy = startY + height / 2 - 45;
  // Destination: above/at target
  const tx = target.x - 50;
  const ty = target.y - 45;

  // ── DELETE: gravity-fall arc — rises briefly then drops hard ──
  // ── ARCHIVE: smooth lateral glide, gentle upward arc ──
  const xKeyframes = type === "delete"
    ? [ox, ox + (tx - ox) * 0.35 - 30, tx]
    : [ox, ox + (tx - ox) * 0.5 + (tx > ox ? 20 : -20), tx];

  const yKeyframes = type === "delete"
    ? [oy, oy - 55, ty]          // rises a bit, then falls into bin
    : [oy, oy - 70, ty];          // generous upward arc then settles

  const xTimes = type === "delete" ? [0, 0.28, 1] : [0, 0.45, 1];
  const yTimes = type === "delete" ? [0, 0.22, 1] : [0, 0.5, 1];

  // Rotation: folders tumble naturally as they fly
  const rotateKeyframes = type === "delete"
    ? [0, -12, 8, -4, 0]     // quick wobble then straightens as it drops
    : [0, tx > ox ? 15 : -15, 0];  // lean into direction of travel

  const scaleKeyframes = type === "delete"
    ? [1, 0.88, 0.72, 0.45, 0.1]  // shrinks as it falls into bin
    : [1, 0.80, 0.55, 0.22];       // compress and absorb into archive

  const opacityKeyframes = type === "delete"
    ? [1, 1, 0.9, 0.55, 0]        // stays visible, vanishes at the end
    : [1, 0.95, 0.7, 0];           // fades out as it merges

  const dur = type === "delete" ? 1.1 : 0.72;

  return (
    <motion.div
      style={{ position: "fixed", left: 0, top: 0, width: 100, zIndex: 9999, pointerEvents: "none" }}
      initial={{ x: ox, y: oy, scale: 1, rotate: 0, opacity: 1 }}
      animate={{
        x: xKeyframes,
        y: yKeyframes,
        scale: scaleKeyframes,
        rotate: rotateKeyframes,
        opacity: opacityKeyframes,
      }}
      transition={{
        duration: dur,
        x: { times: xTimes, ease: type === "delete" ? [0.2, 0, 0.6, 1] : "easeInOut" },
        y: { times: yTimes, ease: type === "delete" ? [[0.22, 1.2, 0.5, 1], [0.55, 0, 0.45, 1]] : [[0.3, 1.4, 0.5, 1], [0.6, 0, 0.4, 1]] },
        scale: { ease: "easeIn" },
        rotate: { ease: "easeInOut" },
        opacity: { ease: "easeIn" },
      }}
      onAnimationComplete={onComplete}
    >
      <div style={{ pointerEvents: "none" }}>
        <div className="animated-folder">
          <div className="folder-back" />
          <div className="folder-docs">
            <div className="doc doc-center">
              <div className="doc-line" />
              <div className="doc-line" />
              <div className="doc-line short" />
            </div>
          </div>
          <div className="folder-front" />
        </div>
        <p style={{ fontSize: 11, fontWeight: 500, textAlign: "center", color: "#1a2e35", marginTop: 2, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", width: 100 }}>{name}</p>
      </div>
    </motion.div>
  );
}

/* ── Home ─────────────────────────────────────────────────────────────────── */
function Home() {
  const [folders, setFolders] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [showRenameModal, setShowRenameModal] = useState(false);
  const [folderName, setFolderName] = useState("");
  const [folderDesc, setFolderDesc] = useState("");
  const [renameFolderId, setRenameFolderId] = useState(null);
  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [viewMode, setViewMode] = useState("normal"); // "normal" | "archived"
  const [contextMenu, setContextMenu] = useState(null); // { x, y, folder }
  const [animatingFolder, setAnimatingFolder] = useState(null);
  const [hiddenFolderId, setHiddenFolderId] = useState(null);
  const [trashState, setTrashState] = useState("closed"); // "closed" | "opening" | "impact"
  const [archiveState, setArchiveState] = useState("idle"); // "idle" | "pulse"
  const [confirmDelete, setConfirmDelete] = useState(null); // folder object to confirm deletion
  const [toastEl, showToast] = useToast();
  const [profile, setProfile] = useState(null);

  // Close context menu on click outside
  useEffect(() => {
    const handleClick = () => setContextMenu(null);
    window.addEventListener("click", handleClick);
    return () => window.removeEventListener("click", handleClick);
  }, []);

  useEffect(() => {
    api.getFolders().then(setFolders).catch(() => { }).finally(() => setLoading(false));
    api.getProfile().then(setProfile).catch(() => { });
  }, []);

  const handleAddFolder = async () => {
    if (!folderName.trim()) return;
    setCreating(true);
    try {
      const f = await api.createFolder(folderName.trim(), folderDesc);
      setFolders((p) => [f, ...p]);
      setShowModal(false); setFolderName(""); setFolderDesc("");
    } catch (e) { showToast(e.message, "error"); }
    finally { setCreating(false); }
  };

  const executeDelete = async (id) => {
    setDeletingId(id);
    try {
      await api.deleteFolder(id);
      // Remove folder from state immediately
      setFolders((p) => p.filter((f) => f.id !== id));
      
      showToast("🗑️ Folder deleted", "success", async () => {
        try {
          await api.undoLastAction();
          api.getFolders().then(setFolders).catch(console.error);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    } catch (e) {
      showToast(e.message, "error");
      api.getFolders().then(setFolders).catch(() => { });
    }
    finally { setDeletingId(null); }
  };

  const executeArchive = async (folderId, targetArchivedState) => {
    try {
      await api.updateFolder(folderId, { is_archived: targetArchivedState });
      // State already updated optimistically — no second setFolders needed
    } catch (e) {
      showToast(e.message, "error");
      // Roll back: re-fetch folders from server
      api.getFolders().then(setFolders).catch(() => { });
    }
  };

  const triggerFolderAnimation = (folder, type) => {
    const cardEl = document.querySelector(`[data-folder-id="${folder.id}"]`);
    if (!cardEl) {
      if (type === "delete") executeDelete(folder.id);
      else {
        const target = !folder.is_archived;
        setFolders((p) => p.map(f => f.id === folder.id ? { ...f, is_archived: target } : f));
        executeArchive(folder.id, target);
      }
      return;
    }

    const rect = cardEl.getBoundingClientRect();
    // Capture the TARGET state before any optimistic update
    const targetArchivedState = !folder.is_archived;
    const animData = {
      id: folder.id,
      name: folder.name,
      type,
      startX: rect.left,
      startY: rect.top,
      width: rect.width,
      height: rect.height,
      targetArchivedState, // store so handleAnimationComplete uses it directly
    };

    // Optimistically update the grid immediately (no waiting for API)
    if (type === "archive" || type === "unarchive") {
      setFolders((p) => p.map(f => f.id === folder.id ? { ...f, is_archived: targetArchivedState } : f));
    } else if (type === "delete") {
      setFolders((p) => p.filter((f) => f.id !== folder.id));
    }

    setAnimatingFolder(animData);

    if (type === "delete") {
      setTrashState("opening");
    }
  };

  const handleDeleteClick = (folder) => {
    setContextMenu(null);
    setConfirmDelete(folder);
  };

  const handleAnimationComplete = () => {
    if (!animatingFolder) return;
    const { id, type, targetArchivedState } = animatingFolder;

    if (type === "delete") {
      setTrashState("closed");
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          setTrashState("impact");
          setTimeout(() => setTrashState("closed"), 900);
        });
      });
      executeDelete(id);
    } else {
      setTimeout(() => {
        setArchiveState("pulse");
        setTimeout(() => setArchiveState("idle"), 500);
      }, 40);
      // Use the stored targetArchivedState directly — state is already toggled
      // optimistically so we must NOT call executeArchive which would flip again
      executeArchive(id, targetArchivedState);
    }

    setAnimatingFolder(null);
    setHiddenFolderId(null);
  };

  const handleRename = async () => {
    if (!folderName.trim()) return;
    setCreating(true);
    try {
      await api.updateFolder(renameFolderId, { name: folderName.trim() });
      setFolders((p) => p.map(f => f.id === renameFolderId ? { ...f, name: folderName.trim() } : f));
      setShowRenameModal(false); setFolderName("");
    } catch (e) { showToast(e.message, "error"); }
    finally { setCreating(false); }
  };

  const openRenameModal = (folder) => {
    setRenameFolderId(folder.id);
    setFolderName(folder.name);
    setShowRenameModal(true);
  };

  const filtered = folders.filter((f) => {
    const matchesSearch = f.name.toLowerCase().includes(search.toLowerCase());
    const isArchivedFolder = Boolean(f.is_archived);
    return matchesSearch && (viewMode === "archived" ? isArchivedFolder : !isArchivedFolder);
  });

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

        <Link to="/profile" style={{ marginLeft: "auto", textDecoration: "none" }}>
          {profile ? (
            profile.profile_pic_url ? (
              <img
                src={api.getProfilePicUrl(profile.id)}
                alt="Profile"
                className="nav-profile-avatar"
              />
            ) : (
              <div className="nav-profile-avatar-fallback">
                {profile.name ? profile.name.charAt(0).toUpperCase() : "?"}
              </div>
            )
          ) : (
            <div className="profile_logo_wrapper">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="profile_svg">
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                <circle cx="12" cy="7" r="4"></circle>
              </svg>
            </div>
          )}
        </Link>
      </div>
      <div className="main-content">
        <div className="folders">
          <div className="searchbar">
            <h1 className="folder_header">{viewMode === "archived" ? "ARCHIVED" : "FOLDERS"}</h1>
            <input
              type="text"
              placeholder={viewMode === "archived" ? "Search archived..." : "Search folders..."}
              className="search_bar"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="folders_actions">
            {viewMode === "normal" && (
              <button onClick={() => { setFolderName(""); setFolderDesc(""); setShowModal(true); }} className="new_task_box" style={{ marginTop: 0, alignSelf: 'flex-start' }}>
                <div className="new_button">
                  <span style={{ fontWeight: "bold" }}>NEW</span>
                  <span>✏️</span>
                </div>
              </button>
            )}
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={viewMode}
              className="folder_rack"
              initial={{ opacity: 0, x: viewMode === "archived" ? 60 : -60 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: viewMode === "archived" ? -60 : 60 }}
              transition={{ type: "spring", stiffness: 220, damping: 22 }}
            >
              {loading && [1, 2, 3, 4].map((i) => (
                <div key={i} className="folder_item_wrapper">
                  <div className="skeleton skeleton-folder" />
                  <div className="skeleton skeleton-text" />
                </div>
              ))}
              {!loading && filtered.length === 0 && (
                <p style={{ padding: "10px", color: "#777", marginTop: 100, width: "100%", textAlign: "center" }}>
                  {search ? "No folders match." : viewMode === "archived" ? "No archived folders." : "No folders yet. Click NEW to create one!"}
                </p>
              )}
              {!loading && filtered.map((folder) => (
                <motion.div
                  key={folder.id}
                  data-folder-id={folder.id}
                  className={`folder_item_wrapper${deletingId === folder.id ? " deleting" : ""}`}
                  style={{ opacity: hiddenFolderId === folder.id ? 0 : (deletingId === folder.id ? 0.4 : 1) }}
                  variants={{ hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0 } }}
                  onContextMenu={(e) => { e.preventDefault(); setContextMenu({ x: e.clientX, y: e.clientY, folder }); }}
                >
                  <Link to={`/project_folder/${folder.id}`} className="folder_item">
                    <AnimatedFolder />
                    <p className="folder_name">{folder.name}</p>
                  </Link>
                  {deletingId === folder.id && (
                    <button className="folder_delete_btn" disabled>
                      <span className="btn-spinner btn-spinner--dark" style={{ width: 10, height: 10 }} />
                    </button>
                  )}
                </motion.div>
              ))}
            </motion.div>
          </AnimatePresence>

          {/* Absolute Dashboard Actions */}
          <button
            id="dashboard-archive-btn"
            className={`archive_btn absolute-bottom-left ${archiveState}`}
            onClick={() => setViewMode(viewMode === "normal" ? "archived" : "normal")}
            style={viewMode === "archived" ? { background: '#7f8c8d' } : {}}
          >
            {viewMode === "normal" ? "Archive" : "Exit Archive"}
          </button>

          <div id="dashboard-trash-bin" className="trash-bin-container">
            <div className={`trash-bin-lid ${trashState}`} style={{ backgroundImage: `url(${trash_b})` }} />
            <div className={`trash-bin-body ${trashState}`} style={{ backgroundImage: `url(${trash_b})` }} />
          </div>

          {/* Flying Clone Component */}
          {animatingFolder && (
            <FlyingClone
              data={animatingFolder}
              onComplete={handleAnimationComplete}
            />
          )}
        </div>

        {contextMenu && (
          <div className="context_menu" style={{ top: contextMenu.y, left: contextMenu.x }}>
            <button className="context_menu_item" onClick={() => openRenameModal(contextMenu.folder)}>Change name</button>
            <button className="context_menu_item" onClick={() => { triggerFolderAnimation(contextMenu.folder, contextMenu.folder.is_archived ? "unarchive" : "archive"); setContextMenu(null); }}>
              {contextMenu.folder.is_archived ? "Unarchive" : "Archive"}
            </button>
            <button className="context_menu_item delete" onClick={() => handleDeleteClick(contextMenu.folder)}>Delete</button>
          </div>
        )}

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

      {showRenameModal && (
        <Modal title="Rename Folder" onClose={() => setShowRenameModal(false)}>
          <div className="modal-body">
            <label>New Name *</label>
            <input
              autoFocus
              className="modal-input"
              value={folderName}
              onChange={(e) => setFolderName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleRename()}
            />
          </div>
          <div className="modal-footer">
            <button className="modal-cancel" onClick={() => setShowRenameModal(false)}>Cancel</button>
            <button
              className="modal-confirm"
              onClick={handleRename}
              disabled={creating || !folderName.trim()}
            >
              {creating ? <><span className="btn-spinner" />Saving...</> : "Save"}
            </button>
          </div>
        </Modal>
      )}

      {/* Archive Modal Removed. View is now inline-swapped. */}

      {confirmDelete && (
        <ConfirmModal
          title="Delete Folder"
          message={`“${confirmDelete.name}” and all its files, notes, and tasks will be permanently deleted. This cannot be undone unless you undo immediately.`}
          confirmLabel="Delete Forever"
          expectedText={confirmDelete.name}
          onCancel={() => setConfirmDelete(null)}
          onConfirm={() => {
            const folder = confirmDelete;
            setConfirmDelete(null);
            triggerFolderAnimation(folder, "delete");
          }}
        />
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
function HomeChatbot({ folders, setFolders }) {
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

  const historyRequest = useRef(0);
  useEffect(() => () => { historyRequest.current++; }, []);

  const newConversation = () => {
    if (chatLoading) return;
    historyRequest.current++;
    setSessionId(uuidv4());
    setMessages([{ role: "bot", text: "👋 Hi! I'm your ResHub assistant. Ask me to open a folder, add tasks, generate documents, or anything else." }]);
    // Refresh history so the old convo appears
    api.getGlobalHistory().then(setSessions).catch(() => { });
  };

  const loadSession = async (s) => {
    if (chatLoading) return;
    const request = ++historyRequest.current;
    try {
      const messages = s.messages ?? await api.getChatSession(null, s.session_id);
      if (request !== historyRequest.current) return;
      setSessionId(s.session_id);
      setMessages(messages.map(m => ({ role: m.role === "assistant" ? "bot" : m.role, text: m.text })));
      setShowHistory(false);
    } catch {
      if (request === historyRequest.current) window.alert("Could not load conversation. Please retry.");
    }
  };

  const deleteSession = async (e, sid) => {
    e.stopPropagation();
    if (chatLoading) return;
    historyRequest.current++;
    setDeletingSession(sid);
    try {
      await api.deleteGlobalSession(sid);
      setSessions(p => p.filter(s => s.session_id !== sid));
      if (sid === sessionId) newConversation();
    } catch {
      window.alert("Could not delete conversation. Please retry.");
    } finally {
      setDeletingSession(null);
    }
  };

  const chatEndRef = useRef();
  const textareaRef = useRef(null);

  // Pre-fetch history on mount for instant sidebar
  useEffect(() => {
    api.getGlobalHistory().then(setSessions).catch(() => { });
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleFolderSelectForTask = async (opt) => {
    const folderId = opt.value;
    const taskText = pendingTask;
    setPendingTask(null);
    setMessages((p) => p.filter((m) => !m.isConfirm));
    historyRequest.current++;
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
    historyRequest.current++;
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
                next[next.length - 1] = { ...last, text: chunk };
              }
              return next;
            });
          }
        },
        (res) => {
          api.getGlobalHistory().then(setSessions).catch(console.error);
          if (res.saved === false) window.alert("Reply received, but chat history was not saved.");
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
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 20h9" /><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" /></svg>
              New Chat
            </button>
            <p className="history-label">Recent</p>
            {sessions.length === 0 && (
              <p className="history-empty">No conversations yet.</p>
            )}
            <div className="history-list">
              {sessions.map((s) => {
                const title = s.session_title || s.preview || s.messages?.[0]?.text?.slice(0, 40) || "Conversation";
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
                        : <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6" /><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" /><path d="M10 11v6" /><path d="M14 11v6" /></svg>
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