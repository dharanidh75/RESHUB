import { useRef, useState } from "react";
import { api } from "./api";

export function useExport(mode = "detailed", name = "document") {
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const pending = useRef(false);
  async function generate(folderId, fmt) {
    if (pending.current) return;
    pending.current = true;
    setBusy(fmt);
    setError("");
    try {
      const blob = await api.downloadDocument(folderId, fmt, mode);
      setFile({ blob, fmt, name: name + "." + api.documentExtension(fmt) });
    } catch (err) { setError(err.message); }
    finally { pending.current = false; setBusy(""); }
  }
  return { generate, busy, file, error, close: () => setFile(null) };
}
