/**
 * ARIA V3 — Operational Copilot Chat Component
 * =============================================
 * RAG-powered conversational interface for NH₃ chiller operators.
 * Allows natural language Q&A grounded in technical documentation.
 */

import React, { useRef, useState, useEffect } from "react";
import { Send, Bot, User, AlertTriangle, BookOpen, Loader2 } from "lucide-react";

interface RetrievedChunk {
  source: string;
  content: string;
  similarity: number;
  chunk_index: number;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: string[];
  chunks?: RetrievedChunk[];
  model?: string;
  tokens?: number;
  timestamp: Date;
  isLoading?: boolean;
}

interface CopilotChatProps {
  chillerId?: string;
}

const SUGGESTED_QUESTIONS = [
  "What does a drop in suction pressure indicate?",
  "How do I diagnose condenser fouling?",
  "What are the safety protocols for an NH₃ leak?",
  "CHILLER-01 has anomaly score 0.82. What should I check?",
  "What is the normal compression ratio range?",
];

export const CopilotChat: React.FC<CopilotChatProps> = ({ chillerId }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Hello! I'm ARIA Copilot, your NH₃ chiller operations assistant. " +
        "I can help you diagnose faults, interpret sensor readings, and " +
        "guide you through safety procedures. What would you like to know?",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [showSources, setShowSources] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = async (question: string) => {
    if (!question.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: question,
      timestamp: new Date(),
    };

    const loadingMessage: ChatMessage = {
      id: `loading-${Date.now()}`,
      role: "assistant",
      content: "",
      timestamp: new Date(),
      isLoading: true,
    };

    setMessages((prev) => [...prev, userMessage, loadingMessage]);
    setInput("");
    setIsLoading(true);

    try {
      const response = await fetch("/api/v1/copilot/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          chiller_id: chillerId || null,
          top_k: 5,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();

      const assistantMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: data.answer,
        sources: data.sources,
        chunks: data.retrieved_chunks,
        model: data.model_used,
        tokens: data.tokens_used,
        timestamp: new Date(),
      };

      setMessages((prev) => [
        ...prev.filter((m) => !m.isLoading),
        assistantMessage,
      ]);
    } catch (err) {
      const errorMessage: ChatMessage = {
        id: `error-${Date.now()}`,
        role: "assistant",
        content:
          "I'm sorry, I couldn't process your question right now. " +
          "Please check that the RAG service is running and try again.",
        timestamp: new Date(),
      };
      setMessages((prev) => [
        ...prev.filter((m) => !m.isLoading),
        errorMessage,
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  };

  return (
    <div className="flex flex-col h-full bg-gray-900 rounded-xl border border-gray-700 overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-3 px-4 py-3 bg-gray-800 border-b border-gray-700">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-600">
          <Bot className="w-4 h-4 text-white" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-white">ARIA Copilot</h3>
          <p className="text-xs text-gray-400">
            RAG-powered · NH₃ Operations Expert
            {chillerId && (
              <span className="ml-2 text-blue-400">· {chillerId}</span>
            )}
          </p>
        </div>
        <div className="ml-auto flex items-center gap-1">
          <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
          <span className="text-xs text-gray-400">Online</span>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 min-h-0">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
          >
            {/* Avatar */}
            <div
              className={`flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center ${
                msg.role === "user" ? "bg-indigo-600" : "bg-blue-600"
              }`}
            >
              {msg.role === "user" ? (
                <User className="w-3.5 h-3.5 text-white" />
              ) : (
                <Bot className="w-3.5 h-3.5 text-white" />
              )}
            </div>

            {/* Bubble */}
            <div
              className={`max-w-[80%] ${
                msg.role === "user" ? "items-end" : "items-start"
              } flex flex-col gap-1`}
            >
              <div
                className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-indigo-600 text-white rounded-tr-sm"
                    : "bg-gray-800 text-gray-100 rounded-tl-sm border border-gray-700"
                }`}
              >
                {msg.isLoading ? (
                  <div className="flex items-center gap-2 text-gray-400">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Searching knowledge base…</span>
                  </div>
                ) : (
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                )}
              </div>

              {/* Sources */}
              {msg.sources && msg.sources.length > 0 && (
                <div className="flex items-center gap-2">
                  <button
                    onClick={() =>
                      setShowSources(
                        showSources === msg.id ? null : msg.id
                      )
                    }
                    className="flex items-center gap-1 text-xs text-blue-400 hover:text-blue-300 transition-colors"
                  >
                    <BookOpen className="w-3 h-3" />
                    {msg.sources.length} source
                    {msg.sources.length > 1 ? "s" : ""}
                  </button>
                  {msg.model && (
                    <span className="text-xs text-gray-600">
                      · {msg.model}
                    </span>
                  )}
                  {msg.tokens && (
                    <span className="text-xs text-gray-600">
                      · {msg.tokens} tokens
                    </span>
                  )}
                </div>
              )}

              {/* Expanded sources */}
              {showSources === msg.id && msg.chunks && (
                <div className="mt-1 space-y-2 w-full">
                  {msg.chunks.map((chunk, i) => (
                    <div
                      key={i}
                      className="bg-gray-800/50 border border-gray-700 rounded-lg p-3 text-xs"
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-blue-400 font-medium truncate">
                          {chunk.source}
                        </span>
                        <span className="text-gray-500 ml-2 flex-shrink-0">
                          {(chunk.similarity * 100).toFixed(1)}% match
                        </span>
                      </div>
                      <p className="text-gray-400 line-clamp-3">
                        {chunk.content}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              <span className="text-xs text-gray-600">
                {msg.timestamp.toLocaleTimeString()}
              </span>
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Suggested Questions */}
      {messages.length <= 1 && (
        <div className="px-4 pb-2">
          <p className="text-xs text-gray-500 mb-2">Suggested questions:</p>
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => sendMessage(q)}
                className="text-xs px-3 py-1.5 bg-gray-800 hover:bg-gray-700 text-gray-300 rounded-full border border-gray-700 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Input */}
      <div className="p-4 border-t border-gray-700 bg-gray-800">
        <div className="flex gap-2 items-end">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about chiller operations, faults, or safety procedures…"
            rows={1}
            className="flex-1 bg-gray-700 text-gray-100 placeholder-gray-500 rounded-xl px-4 py-2.5 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 border border-gray-600"
            style={{ minHeight: "42px", maxHeight: "120px" }}
            disabled={isLoading}
          />
          <button
            onClick={() => sendMessage(input)}
            disabled={!input.trim() || isLoading}
            className="flex-shrink-0 w-10 h-10 flex items-center justify-center rounded-xl bg-blue-600 hover:bg-blue-500 disabled:bg-gray-700 disabled:text-gray-500 text-white transition-colors"
          >
            {isLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
          </button>
        </div>
        <p className="text-xs text-gray-600 mt-1.5 text-center">
          Answers grounded in NH₃ chiller technical documentation via RAG
        </p>
      </div>
    </div>
  );
};

export default CopilotChat;
