// The backend emits one JSON event per SSE data line.
export async function readChatStream(body, onChunk, onMetadata, onStatus) {
  if (!body) throw new Error("No chat stream received.");
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "", answer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split("\n");
      buffer = done ? "" : lines.pop();
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        let data;
        try { data = JSON.parse(line.slice(5)); }
        catch { throw new Error("Invalid chat response. Please retry."); }
        if (data.type === "metadata") {
          onMetadata(data);
          return;
        }
        if (data.type === "status") onStatus?.(data.message);
        if (data.type === "delta" || data.type === "chunk") {
          answer = data.type === "delta" ? answer + data.text : data.text;
          onChunk(answer);
        }
      }
      if (done) throw new Error("Reply interrupted. Check history before retrying.");
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
