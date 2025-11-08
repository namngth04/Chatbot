import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ChatMessage, StreamUpdate } from "../types";

const DEFAULT_API_BASE = "http://localhost:8000";

function createSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return Math.random().toString(36).slice(2);
}

const ChatPanel = () => {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const sessionIdRef = useRef<string>("");

  const apiBase = useMemo(() => {
    return import.meta.env.VITE_API_BASE || DEFAULT_API_BASE;
  }, []);

  useEffect(() => {
    if (!sessionIdRef.current) {
      const persisted = localStorage.getItem("chatbot-session-id");
      if (persisted) {
        sessionIdRef.current = persisted;
      } else {
        const generated = createSessionId();
        sessionIdRef.current = generated;
        localStorage.setItem("chatbot-session-id", generated);
      }
    }

    return () => {
      eventSourceRef.current?.close();
    };
  }, []);

  const handleStreamUpdate = useCallback((update: StreamUpdate) => {
    // Trace bị ẩn trên UI; giữ lại nếu cần debug trong tương lai.
    if (update.agent_response || update.final_answer) {
      setMessages((prev) => {
        const next = [...prev];
        const content = update.final_answer ?? update.agent_response ?? "";
        const intent = update.intent;

        let lastAssistantIndex = -1;
        for (let i = next.length - 1; i >= 0; i -= 1) {
          if (next[i].type === "assistant") {
            lastAssistantIndex = i;
            break;
          }
        }

        if (lastAssistantIndex >= 0) {
          next[lastAssistantIndex] = {
            ...next[lastAssistantIndex],
            content,
            intent,
          };
        } else {
          next.push({
            type: "assistant",
            content,
            intent,
          });
        }

        return next;
      });
    }
  }, []);

  const sendQuestion = useCallback(
    (question: string) => {
      setIsStreaming(true);
      setError(null);
      // Trace bị ẩn khỏi UI nên không cập nhật state ở đây.

      setMessages((prev) => [
        ...prev,
        {
          type: "user",
          content: question,
        },
        {
          type: "assistant",
          content: "Đang tổng hợp câu trả lời...",
          intent: undefined,
        },
      ]);

      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }

      const sessionId =
        sessionIdRef.current || createSessionId();
      if (!sessionIdRef.current) {
        sessionIdRef.current = sessionId;
        localStorage.setItem("chatbot-session-id", sessionId);
      }

      const params = new URLSearchParams({
        question,
        session_id: sessionId,
      });
      const url = `${apiBase}/chat/stream?${params.toString()}`;
      const es = new EventSource(url);
      eventSourceRef.current = es;

      es.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as StreamUpdate & { event?: string };
          if (data && data.event === "done") {
            setIsStreaming(false);
            es.close();
            eventSourceRef.current = null;
            return;
          }
          handleStreamUpdate(data);
        } catch (err) {
          console.error("Không thể parse dữ liệu SSE:", err);
        }
      };

      es.onerror = (evt) => {
        if (es.readyState === EventSource.CLOSED) {
          es.close();
          eventSourceRef.current = null;
          setIsStreaming(false);
          return;
        }
        console.error("SSE error", evt);
        setError("Không thể kết nối SSE. Kiểm tra server.");
        setIsStreaming(false);
        es.close();
        eventSourceRef.current = null;
      };
    },
    [apiBase, handleStreamUpdate]
  );

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const question = input.trim();
    if (!question || isStreaming) {
      return;
    }
    sendQuestion(question);
    setInput("");
  };

  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: "1.5rem",
        minHeight: "0",
      }}
    >
      <section
        style={{
          display: "flex",
          flexDirection: "column",
          borderRadius: "12px",
          border: "1px solid #cbd5f5",
          background: "#fff",
          overflow: "hidden",
        }}
      >
        <div style={{ padding: "1rem", flex: 1, overflowY: "auto" }}>
          {messages.length === 0 && (
            <p style={{ color: "#64748b" }}>
              Nhập câu hỏi để bắt đầu. Ví dụ: "Tôi có phải làm việc thứ bảy không?"
            </p>
          )}
          {messages.map((msg, idx) => (
            <article
              key={idx}
              style={{
                marginBottom: "1rem",
                padding: "0.75rem 1rem",
                borderRadius: "8px",
                background: msg.type === "user" ? "#e2e8f0" : "#ecfdf5",
                alignSelf: msg.type === "user" ? "flex-end" : "flex-start",
                maxWidth: "90%",
              }}
            >
              <strong style={{ display: "block", marginBottom: "0.25rem" }}>
                {msg.type === "user" ? "Bạn" : "Chatbot"}
              </strong>
              <span>{msg.content}</span>
              {msg.intent && (
                <em style={{ display: "block", marginTop: "0.5rem", color: "#0f766e" }}>
                  Ý định: {msg.intent}
                </em>
              )}
            </article>
          ))}
          {isStreaming && (
            <p style={{ color: "#0f172a" }}>Đang tổng hợp câu trả lời...</p>
          )}
          {error && <p style={{ color: "#b91c1c" }}>{error}</p>}
        </div>
        <form
          onSubmit={handleSubmit}
          style={{
            padding: "1rem",
            borderTop: "1px solid #e2e8f0",
            display: "flex",
            gap: "0.75rem",
          }}
        >
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Đặt câu hỏi về chính sách/quy trình..."
            style={{
              flex: 1,
              padding: "0.75rem",
              borderRadius: "999px",
              border: "1px solid #cbd5f5",
              fontSize: "1rem",
            }}
          />
          <button
            type="submit"
            disabled={isStreaming || !input.trim()}
            style={{
              padding: "0.75rem 1.5rem",
              borderRadius: "999px",
              background: isStreaming ? "#94a3b8" : "#2563eb",
              color: "#fff",
              border: "none",
              fontWeight: 600,
              cursor: isStreaming ? "not-allowed" : "pointer",
            }}
          >
            Gửi
          </button>
        </form>
      </section>

    </div>
  );
};

export default ChatPanel;

