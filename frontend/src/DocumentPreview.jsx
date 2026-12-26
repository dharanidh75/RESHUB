import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { officePreview } from "./officePreview";

function PreviewDialog({ file, close }) {
  const ref = useRef(null);
  const [url, setUrl] = useState("");
  const [text, setText] = useState("Preparing preview…");
  useEffect(() => {
    const dialog = ref.current;
    const src = URL.createObjectURL(file.blob);
    let active = true;
    dialog.showModal();
    Promise.resolve(src).then(value => { if (active) setUrl(value); });
    if (file.fmt !== "pdf") officePreview(file.blob)
      .then(value => { if (active) setText(value); })
      .catch(() => { if (active) setText("Preview unavailable. Download to open this file."); });
    return () => {
      active = false;
      dialog.close();
      URL.revokeObjectURL(src);
    };
  }, [file]);
  return createPortal(<dialog ref={ref} className="rh-preview" aria-label="Document preview"
    onCancel={e => { e.preventDefault(); close(); }}>
    <header><strong>{file.name}</strong>
      {url && <a href={url} download={file.name}>Download</a>}
      <button onClick={close} aria-label="Close preview">Close</button>
    </header>
    {file.fmt === "pdf" ? url && <iframe title={file.name} src={url} /> :
      <article><h2>Text preview</h2><div>{text}</div></article>}
  </dialog>, document.body);
}

export default function DocumentPreview({ exporter }) {
  if (exporter.busy) return <p className="rh-status" role="status">Preparing document…</p>;
  if (exporter.error) return <p className="rh-error" role="alert">{exporter.error}</p>;
  return exporter.file && <PreviewDialog file={exporter.file} close={exporter.close} />;
}
