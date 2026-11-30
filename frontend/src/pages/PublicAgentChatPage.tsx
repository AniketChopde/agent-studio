import React, { useState, useEffect, useRef } from "react";
import { useParams } from "react-router-dom";
import { fetchEventSource } from "@microsoft/fetch-event-source";
import { Bot, Send, RotateCcw, Loader2, AlertCircle, Sparkles, Mic, Square, Volume2, VolumeX } from "lucide-react";
import { FormattedMessage } from "../components/chat/FormattedMessage";
import { BACKEND_URL } from "../api/client";

interface PublicAgentMeta {
  slug: string;
  name: string;
  description?: string;
  welcome_message: string;
  starters: string[];
  is_published: boolean;
  voice_enabled?: boolean;
}

interface ChatMessage {
  id: string;
  role: "human" | "ai";
  content: string;
}

const API_BASE = BACKEND_URL;

export const PublicAgentChatPage: React.FC = () => {
  const { slug } = useParams<{ slug: string }>();
  const [meta, setMeta] = useState<PublicAgentMeta | null>(null);
  const [loadingMeta, setLoadingMeta] = useState(true);
  const [metaError, setMetaError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(true);

  const scrollRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    if (!slug) return;
    setLoadingMeta(true);
    setMetaError(null);
    fetch(`${API_BASE}/v1/agents/${slug}/public`)
      .then(async (res) => {
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || "Agent not found");
        }
        return res.json();
      })
      .then((data: PublicAgentMeta) => {
        setMeta(data);
      })
      .catch((err) => {
        setMetaError(err.message || "Failed to load agent");
      })
      .finally(() => setLoadingMeta(false));
  }, [slug]);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, isStreaming]);

  const handleReset = () => {
    abortRef.current?.abort();
    setMessages([]);
    setConversationId(null);
    setChatError(null);
    setIsStreaming(false);
  };

  const handleSend = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || isStreaming || !slug) return;

    setChatError(null);
    const userId = `human-${Date.now()}`;
    const aiId = `ai-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      { id: userId, role: "human", content: text },
      { id: aiId, role: "ai", content: "" },
    ]);
    setInput("");
    setIsStreaming(true);

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    let fullText = "";

    try {
      await fetchEventSource(`${API_BASE}/v1/agents/${slug}/public-chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId,
        }),
        signal: ctrl.signal,
        openWhenHidden: true,
        onopen: async (res) => {
          if (!res.ok) {
            const errBody = await res.json().catch(() => ({}));
            throw new Error(errBody.detail || `Request failed (${res.status})`);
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
                prev.map((m) => (m.id === aiId ? { ...m, content: fullText } : m))
              );
            } else if (msg.event === "done") {
              setIsStreaming(false);
              ctrl.abort();
              if (meta?.voice_enabled && autoSpeak && fullText.trim()) {
                fetch(`${API_BASE}/v1/voice/tts`, {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ text: fullText.slice(0, 2000) }),
                })
                  .then((r) => (r.ok ? r.blob() : null))
                  .then((blob) => {
                    if (blob) {
                      const url = URL.createObjectURL(blob);
                      const audio = new Audio(url);
                      audio.onended = () => URL.revokeObjectURL(url);
                      audio.play().catch(() => {});
                    }
                  })
                  .catch(() => {});
              }
            } else if (msg.event === "error") {
              setChatError(data.message || "An error occurred during execution.");
              setIsStreaming(false);
              ctrl.abort();
            }
          } catch {
            // Ignore malformed keepalive chunks
          }
        },
        onerror: (err) => {
          setChatError(err?.message || "Failed to connect to agent.");
          setIsStreaming(false);
          throw err;
        },
        onclose: () => {
          setIsStreaming(false);
        },
      });
    } catch (err: any) {
      if (err?.name !== "AbortError") {
        setChatError(err?.message || "Connection failed");
      }
      setIsStreaming(false);
    }
  };

  const handleToggleRecording = async () => {
    if (isRecording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      return;
    }
    setChatError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        const form = new FormData();
        form.append("audio", blob, "speech.webm");
        try {
          const res = await fetch(`${API_BASE}/v1/voice/stt`, { method: "POST", body: form });
          if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || "Deepgram STT failed");
          }
          const data = await res.json();
          if (data.transcript) {
            handleSend(data.transcript);
          } else {
            setChatError("No speech detected. Please try again.");
          }
        } catch (err: any) {
          setChatError(err?.message || "Voice transcription failed");
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch (err: any) {
      setChatError(err?.message || "Microphone permission denied");
    }
  };

  if (loadingMeta) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <Loader2 className="w-6 h-6 text-sky-600 animate-spin" />
      </div>
    );
  }

  if (metaError || !meta) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl p-6 text-center shadow-sm space-y-2">
          <AlertCircle className="w-8 h-8 text-rose-500 mx-auto" />
          <h1 className="text-base font-semibold text-slate-900">Agent Unavailable</h1>
          <p className="text-xs text-slate-500">{metaError || "This deployed app could not be found."}</p>
        </div>
      </div>
    );
  }

  if (!meta.is_published) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl p-6 text-center shadow-sm space-y-2">
          <Bot className="w-8 h-8 text-slate-400 mx-auto" />
          <h1 className="text-base font-semibold text-slate-900">{meta.name}</h1>
          <p className="text-xs text-slate-500">
            This agent has not been published yet. Publish a version in Agent Studio to make it live.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Header */}
      <header className="h-14 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-sky-600 text-white flex items-center justify-center shrink-0">
            <Bot className="w-4.5 h-4.5" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-semibold text-slate-900 truncate">{meta.name}</h1>
              <span className="inline-flex items-center gap-1 text-[10px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                Live
              </span>
            </div>
            {meta.description && (
              <p className="text-[11px] text-slate-500 truncate">{meta.description}</p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          {meta.voice_enabled && (
            <button
              onClick={() => setAutoSpeak((v) => !v)}
              className={`p-1.5 rounded-lg border transition ${
                autoSpeak
                  ? "bg-sky-50 text-sky-600 border-sky-200"
                  : "bg-white text-slate-400 border-slate-200 hover:text-slate-600"
              }`}
              title={autoSpeak ? "Voice TTS On" : "Voice TTS Muted"}
            >
              {autoSpeak ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            </button>
          )}
          <button
            onClick={handleReset}
            className="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg border border-slate-200 transition"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">New Chat</span>
          </button>
        </div>
      </header>

      {/* Messages Area */}
      <main ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-6">
        <div className="max-w-2xl mx-auto space-y-4">
          {messages.length === 0 ? (
            <div className="pt-8 text-center space-y-5">
              <div className="w-12 h-12 rounded-2xl bg-sky-50 border border-sky-100 text-sky-600 flex items-center justify-center mx-auto">
                <Sparkles className="w-6 h-6" />
              </div>
              <div className="space-y-1.5">
                <h2 className="text-base font-semibold text-slate-900">{meta.name}</h2>
                <p className="text-sm text-slate-600 max-w-md mx-auto leading-relaxed">
                  {meta.welcome_message}
                </p>
              </div>
              {meta.starters && meta.starters.length > 0 && (
                <div className="flex flex-wrap justify-center gap-2 pt-2">
                  {meta.starters.map((starter, i) => (
                    <button
                      key={i}
                      onClick={() => handleSend(starter)}
                      className="text-xs px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-700 hover:border-sky-300 hover:bg-sky-50/50 transition shadow-2xs text-left"
                    >
                      {starter}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`flex ${m.role === "human" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    m.role === "human"
                      ? "bg-sky-600 text-white rounded-br-sm whitespace-pre-wrap"
                      : "bg-white border border-slate-200 text-slate-800 rounded-bl-sm shadow-2xs"
                  }`}
                >
                  {m.content ? (
                    m.role === "ai" ? (
                      <FormattedMessage content={m.content} />
                    ) : (
                      m.content
                    )
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-slate-400 text-xs">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Thinking...
                    </span>
                  )}
                </div>
              </div>
            ))
          )}

          {chatError && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{chatError}</span>
            </div>
          )}
        </div>
      </main>

      {/* Input Footer */}
      <footer className="bg-white border-t border-slate-200 px-4 py-3 shrink-0">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="max-w-2xl mx-auto flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={isRecording ? "Listening (click stop)..." : `Message ${meta.name}...`}
            disabled={isStreaming || isRecording}
            className="flex-1 px-4 py-2.5 text-sm bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-sky-500/30 focus:border-sky-500 disabled:opacity-60"
          />
          {meta.voice_enabled && (
            <button
              type="button"
              onClick={handleToggleRecording}
              disabled={isStreaming}
              title={isRecording ? "Stop recording & send" : "Speak (Deepgram STT -> LLM -> TTS)"}
              className={`p-2.5 rounded-xl text-white transition ${
                isRecording
                  ? "bg-rose-600 hover:bg-rose-700 animate-pulse"
                  : "bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-200"
              }`}
            >
              {isRecording ? <Square className="w-4.5 h-4.5" /> : <Mic className="w-4.5 h-4.5" />}
            </button>
          )}
          <button
            type="submit"
            disabled={!input.trim() || isStreaming}
            className="p-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white transition disabled:bg-slate-200 disabled:text-slate-400"
          >
            {isStreaming ? (
              <Loader2 className="w-4.5 h-4.5 animate-spin" />
            ) : (
              <Send className="w-4.5 h-4.5" />
            )}
          </button>
        </form>
      </footer>
    </div>
  );
};
