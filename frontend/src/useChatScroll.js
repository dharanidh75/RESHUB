import { useLayoutEffect, useRef } from "react";

// Only move the message log. scrollIntoView also scrolls its ancestors.
export function useChatScroll(messages, status) {
  const log = useRef(null);
  useLayoutEffect(() => {
    const panel = log.current;
    if (panel) panel.scrollTop = panel.scrollHeight;
  }, [messages, status]);
  return log;
}
