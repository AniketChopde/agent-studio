import React, { useState, useRef, useEffect, useCallback } from "react";
import { Send, Bot, RotateCcw, AlertCircle, Maximize2, Minimize2, GripVertical } from "lucide-react";
import { fetchEventSource } from "@microsoft/fetch-event-source";
import { getAuthToken, API_BASE } from "../../api/client";
import type { AgentConfig, ChatMessage } from "../../types/agent";
import { TracePanel } from "./TracePanel";
import { FormattedMessage } from "./FormattedMessage";

interface TestChatPanelProps {
  agentId: string;
  config: AgentConfig;
  isDraftDirty: boolean;
}

export const TestChatPanel: React.FC<TestChatPanelProps> = ({ agentId, config, isDraftDirty }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [panelWidth, setPanelWidth] = useState<number>(360);
  const [isResizing, setIsResizing] = useState(false);
  const abortCtrlRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const startResizing = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    setIsResizing(true);
    const startX = e.clientX;
    const startWidth = panelWidth;

    const onMouseMove = (moveEvt: MouseEvent) => {
      const delta = startX - moveEvt.clientX;
      const next = Math.min(760, Math.max(280, startWidth + delta));
      setPanelWidth(next);
    };

    const onMouseUp = () => {
      setIsResizing(false);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };

    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
  }, [panelWidth]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleReset = () => {
    if (abortCtrlRef.current) {
      abortCtrlRef.current.abort();
    }
    setMessages([]);
    setConversationId(null);
    setError(null);
  };

  const handleSend = async (messageText: string) => {
    if (!messageText.trim() || isStreaming) return;

    setError(null);
    const userMsgId = `human-${Date.now()}`;
    const aiMsgId = `ai-${Date.now()}`;

    const newMessages: ChatMessage[] = [
      ...messages,
      { id: userMsgId, role: "human", content: messageText },
      { id: aiMsgId, role: "ai", content: "" },
    ];
    setMessages(newMessages);
    setInput("");
    setIsStreaming(true);

    const abortController = new AbortController();
    abortCtrlRef.current = abortController;
    const token = getAuthToken();

    let fullText = "";

    try {
      await fetchEventSource(`${API_BASE}/agents/${agentId}/test-chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message: messageText,
          conversation_id: conversationId,
        }),
        signal: abortController.signal,
        onopen: async (res) => {
          if (!res.ok) {
            throw new Error(`SSE failed with status: ${res.status}`);
          }
        },
        onmessage: (msg) => {
          try {
            const data = JSON.parse(msg.data);
            if (msg.event === "run_started") {
              setConversationId(data.conversation_id);
            } else if (msg.event === "token") {
              fullText += data.text;
              setMessages((prev) =>
                prev.map((m) => (m.id === aiMsgId ? { ...m, content: fullText } : m))
              );
            } else if (msg.event === "done") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === aiMsgId
                    ? {
                        ...m,
                        content: fullText,
                        latency_ms: data.latency_ms,
                        tokens: data.output_tokens + data.input_tokens,
                      }
                    : m
                )
              );
            } else if (msg.event === "error") {
              setError(data.message || "An execution error occurred");
            }
          } catch (e) {
            console.error("Failed to parse event message:", e);
          }
        },
        onerror: (err) => {
          console.error("SSE stream error:", err);
          setError("Failed to stream response from agent");
          setIsStreaming(false);
          throw err;
        },
        onclose: () => {
          setIsStreaming(false);
        },
      });
    } catch (err: any) {
      if (err.name !== "AbortError") {
        setError(err.message || "Connection failed");
      }
      setIsStreaming(false);
    }
  };

  return (
    <div
      style={{ width: `${panelWidth}px` }}
      className={`relative border-l border-slate-200 bg-white flex flex-col h-[calc(100vh-3.5rem)] shrink-0 ${
        isResizing ? "select-none" : ""
      }`}
    >
      {/* Left drag-to-stretch handle */}
      <div
        onMouseDown={startResizing}
        title="Drag to resize chat panel"
        className={`absolute -left-1 top-0 bottom-0 w-2 cursor-col-resize z-20 group flex items-center justify-center ${
          isResizing ? "bg-sky-400/40" : "hover:bg-sky-400/30"
        }`}
      >
        <div className="w-3 h-8 rounded bg-white border border-slate-200 shadow-2xs flex items-center justify-center opacity-0 group-hover:opacity-100 transition">
          <GripVertical className="w-2.5 h-2.5 text-slate-400" />
        </div>
      </div>

      <div className="p-3 border-b border-slate-100 flex items-center justify-between">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-700">Test Chat</span>
          {isDraftDirty && (
            <span className="block text-[10px] text-amber-600 font-medium">Unsaved changes in draft</span>
          )}
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setPanelWidth((w) => (w > 460 ? 360 : 560))}
            className="p-1 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded transition"
            title={panelWidth > 460 ? "Restore chat width" : "Expand chat width"}
          >
            {panelWidth > 460 ? (
              <Minimize2 className="w-3.5 h-3.5" />
            ) : (
              <Maximize2 className="w-3.5 h-3.5" />
            )}
          </button>
          <button
            onClick={handleReset}
            className="p-1 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded transition"
            title="Restart Conversation"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {messages.length === 0 ? (
          <div className="text-center py-10 space-y-3">
            <div className="w-9 h-9 rounded-full bg-sky-50 text-sky-600 flex items-center justify-center mx-auto">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-medium text-slate-800">{config.welcome_message || "How can I help you today?"}</p>
              <p className="text-[11px] text-slate-400 mt-1">Test the draft configuration in real-time.</p>
            </div>
            {config.starters && config.starters.length > 0 && (
              <div className="space-y-1.5 pt-2">
                {config.starters.filter(Boolean).map((st, i) => (
                  <button
                    key={i}
                    onClick={() => handleSend(st)}
                    className="w-full text-left p-2 rounded-lg border border-slate-100 hover:border-sky-300 hover:bg-sky-50/50 text-xs text-slate-600 transition"
                  >
                    {st}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${msg.role === "human" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[92%] p-3 rounded-xl text-xs ${
                  msg.role === "human"
                    ? "bg-sky-600 text-white rounded-br-none whitespace-pre-wrap"
                    : "bg-slate-50 border border-slate-200/80 text-slate-800 rounded-bl-none"
                }`}
              >
                {msg.content ? (
                  msg.role === "ai" ? (
                    <FormattedMessage content={msg.content} />
                  ) : (
                    msg.content
                  )
                ) : isStreaming ? (
                  <span className="animate-pulse text-slate-400">Thinking...</span>
                ) : (
                  ""
                )}
              </div>
              {msg.role === "ai" && (
                <TracePanel latency_ms={msg.latency_ms} tokens={msg.tokens} steps={msg.steps} />
              )}
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {error && (
        <div className="mx-3 mb-2 p-2 rounded bg-red-50 border border-red-200 text-red-600 text-xs flex items-center gap-1.5">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
          <span className="truncate">{error}</span>
        </div>
      )}

      <div className="p-3 border-t border-slate-100">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend(input);
          }}
          className="flex items-center gap-1.5"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isStreaming}
            placeholder="Type a test message..."
            className="flex-1 text-xs border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none disabled:bg-slate-50"
          />
          <button
            type="submit"
            disabled={!input.trim() || isStreaming}
            className="p-2 bg-sky-600 hover:bg-sky-700 disabled:bg-slate-200 text-white rounded-lg transition"
          >
            <Send className="w-3.5 h-3.5" />
          </button>
        </form>
      </div>
    </div>
  );
};
