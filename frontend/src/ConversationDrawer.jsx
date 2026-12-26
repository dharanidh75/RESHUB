import HistoryList from "./HistoryList";

export default function ConversationDrawer({ conversation }) {
  if (!conversation.showHistory) return null;
  return <aside className="history-sidebar" aria-label="Chat history">
    <button className="history-new-btn" disabled={conversation.chatLoading}
      onClick={conversation.newConversation}>+ New chat</button>
    <HistoryList {...conversation.history} />
  </aside>;
}
