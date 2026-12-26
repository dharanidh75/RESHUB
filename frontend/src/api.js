import { auth } from "./firebase";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function getToken() {
  if (auth.currentUser) {
    return await auth.currentUser.getIdToken();
  }
  return null;
}

export function isLoggedIn() {
  return !!auth.currentUser;
}

function redirectToAuth() { window.location.replace("/auth"); }

async function request(method, path, body = null, isFormData = false, asBlob = false) {
  const token = await getToken();
  if (!token) { redirectToAuth(); throw new Error("Not authenticated"); }

  const headers = {};
  headers["Authorization"] = `Bearer ${token}`;
  if (body && !isFormData) headers["Content-Type"] = "application/json";

  const res = await fetch(BASE + path, {
    method,
    headers,
    body: isFormData ? body : body ? JSON.stringify(body) : undefined,
  });

  if (res.status === 401) { redirectToAuth(); throw new Error("Session expired."); }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(Array.isArray(err.detail) ? err.detail.map(item => item.msg).join(". ") : err.detail || "Request failed");
  }
  return asBlob ? res.blob() : res.json();
}

async function requestBlob(path, method = "GET") {
  const token = await getToken();
  const res = await fetch(BASE + path, {
    method,
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Download failed");
  return res.blob();
}

async function requestStream(method, path, body, onChunk, onMetadata, onStatus) {
  const token = await getToken();
  const headers = {
    "Content-Type": "application/json",
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(BASE + path, {
    method,
    headers,
    body: JSON.stringify(body),
  });

  if (res.status === 401) { redirectToAuth(); throw new Error("Session expired."); }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let answer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // save the incomplete line back to the buffer

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;
      const jsonStr = trimmed.slice(6);
      try {
        const data = jsonStr ? JSON.parse(jsonStr) : {};
        if (data.type === "delta") {
          answer += data.text;
          onChunk(answer);
        } else if (data.type === "chunk") {
          onChunk(data.text);
        } else if (data.type === "metadata") {
          onMetadata(data);
        } else if (data.type === "status") {
          if (onStatus) onStatus(data.message);
        }
      } catch (err) {
        console.error("Stream parse error:", err);
      }
    }
  }
}

// ── Session ID management (Principle 4) ──────────────────────────────────────
function getOrCreateSessionId(scopeKey) {
  const storageKey = `reshub_session_${scopeKey}`;
  let id = sessionStorage.getItem(storageKey);
  if (!id) {
    id = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    sessionStorage.setItem(storageKey, id);
  }
  return id;
}

// ── API surface ───────────────────────────────

function conversationUrl(folderId, sid, suffix = "") {
  return "/conversations/" + encodeURIComponent(sid) + suffix +
    (folderId == null ? "" : "?folder_id=" + encodeURIComponent(folderId));
}

export const api = {
  calendar: (start, end, folderId) => {
    const params = new URLSearchParams({start, end});
    if (folderId != null) params.set("folder_id", folderId);
    return request("GET", "/calendar/?" + params);
  },
  reminders: () => request("GET", "/calendar/reminders"),
  book: (project, id, data) => request("PUT", `/folders/${project}/tasks/${id}/schedule`, data),
  clearSlot: (project, id) => request("DELETE", `/folders/${project}/tasks/${id}/schedule`),
  plans: folder => request("GET", folder == null ? "/plans/" : `/plans/?folder_id=${folder}`),
  plan: id => request("GET", `/plans/${id}`),
  proposePlan: body => request("POST", "/plans/", body),
  advancePlan: (id, step) => request("POST", `/plans/${id}/advance`, {step, confirm: step === 0}),
  cancelPlan: id => request("POST", `/plans/${id}/cancel`),
  downloadPlan: async id => {
    const blob = await request("GET", `/plans/${id}/pdf`, null, false, true);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "roadmap.pdf";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  },
  historyPage: (folderId, q, before, limit) => {
    const path = folderId == null ? "/history/global/" : `/folders/${folderId}/history/`;
    const params = new URLSearchParams({ summaries: "true", q, limit });
    if (before) params.set("before", before);
    return request("GET", path + "?" + params);
  },
  renameConversation: (folderId, sid, title) =>
    request("PATCH", conversationUrl(folderId, sid), { title }),
  conversationMemory: (folderId, sid) =>
    request("GET", conversationUrl(folderId, sid, "/memory")),
  clearMemory: (folderId, sid) =>
    request("DELETE", conversationUrl(folderId, sid, "/memory")),
  // Profile
  getProfile:    ()     => request("GET", "/auth/me"),
  updateProfile: (data) => request("PUT", "/auth/me", data),

  // Profile Picture
  uploadProfilePic: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", "/auth/profile-pic", fd, true);
  },
  deleteProfilePic: () => request("DELETE", "/auth/profile-pic"),
  deleteAccount: () => request("POST", "/auth/delete-account"), // Password removed
  getProfilePicUrl: (userId) => `${BASE}/auth/profile-pic/${userId}`,

  // Folders
  getFolders:   ()           => request("GET", "/folders/"),
  createFolder: (name, desc) => request("POST", "/folders/", { name, description: desc }),
  updateFolder: (id, updates) => request("PUT", `/folders/${id}`, updates),
  deleteFolder: (id) => request("DELETE", `/folders/${id}`),
  undoLastAction: () => request("POST", "/folders/undo"),
  getFolder:    (id)         => request("GET", `/folders/${id}`),

  // Resources
  getResources:   (folderId)             => request("GET", `/folders/${folderId}/resources/`),
  uploadResource: (folderId, file)       => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", `/folders/${folderId}/resources/`, fd, true);
  },
  retryResource: (folderId, resourceId) =>
    request("POST", `/folders/${folderId}/resources/${resourceId}/retry`),
  deleteResource: (folderId, resourceId) =>
    request("DELETE", `/folders/${folderId}/resources/${resourceId}`),

  // View resource in browser or download
  getResourceUrl: (folderId, resourceId) => `${BASE}/folders/${folderId}/resources/${resourceId}/serve/`,

  // Notes
  getNotes:   (folderId)                         => request("GET", `/folders/${folderId}/notes/`),
  createNote: (folderId, title, content)         => request("POST", `/folders/${folderId}/notes/`, { title, content }),
  updateNote: (folderId, noteId, title, content) => request("PUT", `/folders/${folderId}/notes/${noteId}`, { title, content }),
  deleteNote: (folderId, noteId)                 => request("DELETE", `/folders/${folderId}/notes/${noteId}`),

  // Tasks
  getTasks:   (folderId)                 => request("GET", `/folders/${folderId}/tasks/`),
  createTask: (folderId, text, deadline) => request("POST", `/folders/${folderId}/tasks/`, { text, deadline }),
  updateTask: (folderId, taskId, data)   => request("PUT", `/folders/${folderId}/tasks/${taskId}`, data),
  deleteTask: (folderId, taskId)         => request("DELETE", `/folders/${folderId}/tasks/${taskId}`),

  // Chat
  chat: (folderId, message, sessionId, onChunk, onMetadata, onStatus) =>
    requestStream(
      "POST",
      `/folders/${folderId}/chat/`,
      {
        message,
        session_id: sessionId || getOrCreateSessionId(`folder_${folderId}`),
      },
      onChunk,
      onMetadata,
      onStatus
    ),
  globalChat: (message, sessionId, onChunk, onMetadata, onStatus) =>
    requestStream(
      "POST",
      "/chat/global/",
      {
        message,
        session_id: sessionId || getOrCreateSessionId("global"),
      },
      onChunk,
      onMetadata,
      onStatus
    ),

  getChatSession: async (folderId, sid) => {
    const url = folderId ? `/folders/${folderId}/history/` : "/history/global/";
    const rows = await request("GET", url + "?session_id=" + encodeURIComponent(sid));
    const session = rows.find(row => row.session_id === sid);
    if (!session) throw new Error("Conversation unavailable");
    return session.messages;
  },

  // History — folder
  getFolderHistory:    (folderId)                                    => request("GET", `/folders/${folderId}/history/?summaries=true`),
  saveFolderMessage:   (folderId, role, text, intent, sources, sid) =>
    request("POST", `/folders/${folderId}/history/`, { role, text, intent, sources, session_id: sid }),
  deleteFolderSession: (folderId, sessionId)                         =>
    request("DELETE", `/folders/${folderId}/history/${sessionId}`),

  // History — global
  getGlobalHistory:    ()                             => request("GET", "/history/global/?summaries=true"),
  saveGlobalMessage:   (role, text, intent, sid)      =>
    request("POST", "/history/global/", { role, text, intent, session_id: sid }),
  deleteGlobalSession: (sessionId)                    =>
    request("DELETE", `/history/global/${sessionId}`),

  // Document generation
  documentExtension: (fmt) => ({ ppt: "pptx", spreadsheet: "xlsx" }[fmt] || fmt),
  downloadDocument: async (folderId, fmt = "docx", mode = "detailed") => {
    const blob = await requestBlob(`/folders/${folderId}/generate-document/?fmt=${fmt}&mode=${encodeURIComponent(mode)}`, "POST");
    return blob;
  },

  // Folder stats
  getFolderStats: (folderId) => request("GET", `/folders/${folderId}/stats/`),
};