import { AnimatePresence, m } from "framer-motion";
import {
  AlertCircle,
  BookOpen,
  Check,
  Copy,
  FileText,
  History,
  Info,
  Loader2,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  Plus,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  continueMentorMessage,
  createMentorConversation,
  deleteMentorConversation,
  getMentorConversation,
  getMentorStatus,
  listMentorConversations,
  previewMentorContext,
  retryMentorMessage,
  stopMentorMessage,
  streamMentorMessage,
  updateMentorConversation,
} from "../../api/mentor";
import { listSubjects } from "../../api/subjects";
import { APPLE_SPRING } from "../../lib/motion";
import { MentorMessageContent } from "./MentorMessageContent";

const STARTER_PROMPTS = [
  "Explain a topic from my notes.",
  "What should I study today?",
  "Find my missing syllabus topics.",
  "Analyze my previous year questions.",
  "Test me on my weak concepts.",
  "Help me prepare for tomorrow's exam.",
];

const LANGUAGE_OPTIONS = [
  { value: "auto", label: "Auto (EN / HI / Hinglish)" },
  { value: "en", label: "English" },
  { value: "hinglish", label: "Hinglish" },
  { value: "hi", label: "हिंदी (Hindi)" },
];

export function MentorSection() {
  const navigate = useNavigate();

  const [status, setStatus] = useState(null);
  const [subjects, setSubjects] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [selectedSubjectId, setSelectedSubjectId] = useState("");
  const [languagePref, setLanguagePref] = useState("auto");
  const [useExternalAi, setUseExternalAi] = useState(true);
  const [requestConsent, setRequestConsent] = useState(false);

  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState("");

  const [historyOpenDesktop, setHistoryOpenDesktop] = useState(true);
  const [historyOpenMobile, setHistoryOpenMobile] = useState(false);

  const [draft, setDraft] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingMsgId, setStreamingMsgId] = useState(null);
  const [streamStage, setStreamStage] = useState("Thinking…");
  const [copiedId, setCopiedId] = useState(null);

  const [editingConvId, setEditingConvId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [activeCitation, setActiveCitation] = useState(null);
  const [contextPreview, setContextPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const abortRef = useRef(null);
  const partialRef = useRef("");
  const messagesEndRef = useRef(null);
  const scrollContainerRef = useRef(null);
  const shouldAutoScrollRef = useRef(true);
  const textareaRef = useRef(null);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConvId) || null,
    [conversations, activeConvId]
  );

  const loadBootstrap = useCallback(async () => {
    setLoadingInit(true);
    setError("");
    try {
      const [st, subRes, convRes] = await Promise.all([
        getMentorStatus(),
        listSubjects(),
        listMentorConversations(),
      ]);
      setStatus(st);
      setRequestConsent(Boolean(st?.saved_external_ai_consent));
      setUseExternalAi(Boolean(st?.saved_external_ai_consent && st?.gemini_available));
      setSubjects(subRes?.subjects || []);
      const convList = convRes?.conversations || [];
      setConversations(convList);
      if (convList.length > 0) {
        const first = convList[0];
        setActiveConvId(first.id);
        setSelectedSubjectId(first.subject_id ? String(first.subject_id) : "");
        setLanguagePref(first.language_preference || "auto");
        const detail = await getMentorConversation(first.id);
        setMessages(detail?.conversation?.messages || []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI Mentor.");
    } finally {
      setLoadingInit(false);
    }
  }, []);

  useEffect(() => {
    loadBootstrap();
    return () => {
      abortRef.current?.abort();
    };
  }, [loadBootstrap]);

  // Auto-resize composer textarea (keep CSS min-height intact when empty so mobile placeholder never clips)
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    if (!draft) {
      el.style.height = "";
      return;
    }
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [draft]);

  // Smart scroll
  useEffect(() => {
    if (shouldAutoScrollRef.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: isStreaming ? "auto" : "smooth" });
    }
  }, [messages, isStreaming]);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    shouldAutoScrollRef.current = distanceFromBottom < 120;
  };

  const selectConversation = async (convId) => {
    if (isStreaming) return;
    setActiveConvId(convId);
    setHistoryOpenMobile(false);
    setContextPreview(null);
    setLoadingMessages(true);
    setError("");
    try {
      const detail = await getMentorConversation(convId);
      const conv = detail?.conversation;
      setMessages(conv?.messages || []);
      setSelectedSubjectId(conv?.subject_id ? String(conv.subject_id) : "");
      setLanguagePref(conv?.language_preference || "auto");
      shouldAutoScrollRef.current = true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load conversation.");
    } finally {
      setLoadingMessages(false);
    }
  };

  const handleNewChat = async (overrideSubjectId = undefined) => {
    if (isStreaming) return;
    setError("");
    setContextPreview(null);
    const subjVal = overrideSubjectId !== undefined ? overrideSubjectId : selectedSubjectId;
    const parsedSubject = subjVal ? Number(subjVal) : null;
    try {
      const res = await createMentorConversation({
        subjectId: parsedSubject,
        title: "New conversation",
        languagePreference: languagePref,
      });
      const conv = res?.conversation;
      if (conv) {
        setConversations((prev) => [conv, ...prev]);
        setActiveConvId(conv.id);
        setMessages([]);
        setHistoryOpenMobile(false);
        textareaRef.current?.focus();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create conversation.");
    }
  };

  const ensureConversation = async () => {
    if (activeConvId) return activeConvId;
    const parsedSubject = selectedSubjectId ? Number(selectedSubjectId) : null;
    const res = await createMentorConversation({
      subjectId: parsedSubject,
      title: "New conversation",
      languagePreference: languagePref,
    });
    const conv = res?.conversation;
    setConversations((prev) => [conv, ...prev]);
    setActiveConvId(conv.id);
    return conv.id;
  };

  const handleSubjectChange = async (value) => {
    setSelectedSubjectId(value);
    setContextPreview(null);
    if (!activeConvId) return;
    try {
      const res = await updateMentorConversation(activeConvId, {
        subject_id: value ? Number(value) : null,
      });
      if (res?.conversation) {
        setConversations((prev) =>
          prev.map((c) => (c.id === activeConvId ? res.conversation : c))
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update subject.");
    }
  };

  const handleLanguageChange = async (value) => {
    setLanguagePref(value);
    if (!activeConvId) return;
    try {
      const res = await updateMentorConversation(activeConvId, {
        language_preference: value,
      });
      if (res?.conversation) {
        setConversations((prev) =>
          prev.map((c) => (c.id === activeConvId ? res.conversation : c))
        );
      }
    } catch {
      // keep local selection
    }
  };

  const handleRenameSubmit = async (convId) => {
    const trimmed = editingTitle.trim();
    if (!trimmed) {
      setEditingConvId(null);
      return;
    }
    try {
      const res = await updateMentorConversation(convId, { title: trimmed });
      if (res?.conversation) {
        setConversations((prev) =>
          prev.map((c) => (c.id === convId ? res.conversation : c))
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not rename conversation.");
    } finally {
      setEditingConvId(null);
    }
  };

  const handleDeleteConversation = async (convId) => {
    try {
      await deleteMentorConversation(convId);
      setConversations((prev) => {
        const next = prev.filter((c) => c.id !== convId);
        if (activeConvId === convId) {
          if (next.length > 0) {
            selectConversation(next[0].id);
          } else {
            setActiveConvId(null);
            setMessages([]);
          }
        }
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete conversation.");
    }
  };

  const handlePreviewContext = async () => {
    setPreviewLoading(true);
    setError("");
    try {
      const convId = await ensureConversation();
      const preview = await previewMentorContext(convId, draft.trim() || "study overview");
      setContextPreview(preview);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to preview shared context.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const runStreamHandlers = (convId, tempAssistantId = null) => {
    let currentAssistantId = tempAssistantId;
    partialRef.current = "";

    return (eventName, data) => {
      if (eventName === "start") {
        currentAssistantId = data.assistant_message_id;
        setStreamingMsgId(currentAssistantId);
        setStreamStage("Checking your study notes…");
        setConversations((prev) =>
          prev.map((c) =>
            c.id === convId ? { ...c, title: data.conversation_title || c.title } : c
          )
        );
        setMessages((prev) => {
          const next = [...prev];
          if (data.user_message) {
            next.push(data.user_message);
          }
          if (tempAssistantId) {
            return next.map((m) =>
              m.id === tempAssistantId
                ? { ...m, id: currentAssistantId, content: "", status: "streaming", error_message: null }
                : m
            );
          }
          next.push({
            id: currentAssistantId,
            conversation_id: convId,
            role: "assistant",
            content: "",
            status: "streaming",
            provider_used: useExternalAi ? "gemini" : "local_extractive",
            citations: [],
          });
          return next;
        });
      } else if (eventName === "meta") {
        if (data.quota) {
          setStatus((prev) => (prev ? { ...prev, quota: data.quota } : prev));
        }
        setMessages((prev) =>
          prev.map((m) =>
            m.id === currentAssistantId
              ? {
                  ...m,
                  citations: data.citations || [],
                  context_disclosure: data.context_disclosure || null,
                }
              : m
          )
        );
      } else if (eventName === "status") {
        if (data.stage === "generating") {
          setStreamStage("Waiting for Gemini…");
        }
      } else if (eventName === "token") {
        partialRef.current += data.delta || "";
        const snapshot = partialRef.current;
        setMessages((prev) =>
          prev.map((m) => (m.id === currentAssistantId ? { ...m, content: snapshot } : m))
        );
      } else if (eventName === "done") {
        if (data.quota) {
          setStatus((prev) => (prev ? { ...prev, quota: data.quota } : prev));
        }
        if (data.message) {
          setMessages((prev) =>
            prev.map((m) => (m.id === currentAssistantId ? data.message : m))
          );
        }
        setConversations((prev) =>
          prev
            .map((c) =>
              c.id === convId
                ? {
                    ...c,
                    title: data.conversation_title || c.title,
                    updated_at: new Date().toISOString(),
                  }
                : c
            )
            .sort((a, b) => new Date(b.updated_at || 0) - new Date(a.updated_at || 0))
        );
      }
    };
  };

  const handleSend = async (promptOverride = null) => {
    const content = (promptOverride !== null ? promptOverride : draft).trim();
    if (!content || isStreaming) return;
    setError("");
    setDraft("");
    shouldAutoScrollRef.current = true;
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;
    setStreamStage("Starting…");
    let latestMsgId = null;

    try {
      const convId = await ensureConversation();
      const baseHandler = runStreamHandlers(convId);
      const result = await streamMentorMessage(
        convId,
        {
          content,
          useExternalAi,
          externalConsent: requestConsent,
        },
        {
          signal: controller.signal,
          onEvent: (eventName, data) => {
            if (eventName === "start" && data?.assistant_message_id) {
              latestMsgId = data.assistant_message_id;
            }
            baseHandler(eventName, data);
          },
        }
      );
      if (!result?.receivedDone && latestMsgId) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === latestMsgId && m.status === "streaming"
              ? {
                  ...m,
                  status: "failed",
                  error_message:
                    "Connection closed before the response finished. Please click Retry.",
                }
              : m
          )
        );
      }
    } catch (err) {
      if (err?.name !== "AbortError") {
        const msg = err instanceof Error ? err.message : "Failed to get mentor response.";
        setError(msg);
        if (latestMsgId) {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === latestMsgId && m.status === "streaming"
                ? { ...m, status: "failed", error_message: msg }
                : m
            )
          );
        }
      }
    } finally {
      setIsStreaming(false);
      setStreamingMsgId(null);
      abortRef.current = null;
    }
  };

  const handleStop = async () => {
    const activeId = streamingMsgId;
    const partial = partialRef.current;
    abortRef.current?.abort();
    setIsStreaming(false);
    setStreamingMsgId(null);

    if (activeConvId && activeId) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === activeId ? { ...m, content: partial || m.content, status: "stopped" } : m
        )
      );
      try {
        await stopMentorMessage(activeConvId, activeId, partial);
      } catch {
        // best-effort persistence
      }
    }
  };

  const handleRetry = async (messageId) => {
    if (!activeConvId || isStreaming) return;
    setError("");
    setIsStreaming(true);
    setStreamingMsgId(messageId);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const result = await retryMentorMessage(
        activeConvId,
        messageId,
        { useExternalAi, externalConsent: requestConsent },
        {
          signal: controller.signal,
          onEvent: runStreamHandlers(activeConvId, messageId),
        }
      );
      if (!result?.receivedDone) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === messageId && m.status === "streaming"
              ? {
                  ...m,
                  status: "failed",
                  error_message:
                    "Connection closed before the retry finished. Please try again.",
                }
              : m
          )
        );
      }
    } catch (err) {
      if (err?.name !== "AbortError") {
        const msg = err instanceof Error ? err.message : "Retry failed.";
        setError(msg);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === messageId && m.status === "streaming"
              ? { ...m, status: "failed", error_message: msg }
              : m
          )
        );
      }
    } finally {
      setIsStreaming(false);
      setStreamingMsgId(null);
      abortRef.current = null;
    }
  };

  const handleContinue = async (msg) => {
    if (!activeConvId || isStreaming || !msg?.id) return;
    setError("");
    setIsStreaming(true);
    setStreamingMsgId(msg.id);
    setStreamStage("Continuing response…");
    const controller = new AbortController();
    abortRef.current = controller;
    partialRef.current = msg.content || "";

    setMessages((prev) =>
      prev.map((m) =>
        m.id === msg.id ? { ...m, status: "streaming", error_message: null } : m
      )
    );

    try {
      const result = await continueMentorMessage(
        activeConvId,
        msg.id,
        { externalConsent: requestConsent },
        {
          signal: controller.signal,
          onEvent: (eventName, data) => {
            if (eventName === "token") {
              partialRef.current += data.delta || "";
              const snapshot = partialRef.current;
              setMessages((prev) =>
                prev.map((m) => (m.id === msg.id ? { ...m, content: snapshot } : m))
              );
            } else if (eventName === "done") {
              if (data.quota) {
                setStatus((prev) => (prev ? { ...prev, quota: data.quota } : prev));
              }
              if (data.message) {
                setMessages((prev) =>
                  prev.map((m) => (m.id === msg.id ? data.message : m))
                );
              }
            }
          },
        }
      );
      if (!result?.receivedDone) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msg.id && m.status === "streaming"
              ? {
                  ...m,
                  status: "completed",
                  error_code: "truncated",
                  error_message: "Continuation closed early. Click Continue Generating again.",
                }
              : m
          )
        );
      }
    } catch (err) {
      if (err?.name !== "AbortError") {
        const errText = err instanceof Error ? err.message : "Could not continue response.";
        setError(errText);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msg.id && m.status === "streaming"
              ? { ...m, status: "completed", error_code: "truncated", error_message: errText }
              : m
          )
        );
      }
    } finally {
      setIsStreaming(false);
      setStreamingMsgId(null);
      abortRef.current = null;
    }
  };

  const handleCopyMessage = async (msg) => {
    try {
      await navigator.clipboard.writeText(msg.content || "");
      setCopiedId(msg.id);
      setTimeout(() => setCopiedId(null), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const quota = status?.quota;
  const canUseGemini = Boolean(status?.gemini_available && status?.saved_external_ai_consent);

  const renderConversationList = () => (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 border-b border-border-token p-3">
        <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-text-muted">
          <History className="h-3.5 w-3.5" aria-hidden="true" />
          Chats
        </span>
        <button
          type="button"
          onClick={() => handleNewChat()}
          disabled={isStreaming}
          className="inline-flex items-center gap-1 rounded-xl border border-accent/40 bg-accent-soft px-2.5 py-1.5 text-xs font-medium text-text-primary hover:bg-accent/25 transition cursor-pointer disabled:opacity-50"
        >
          <Plus className="h-3.5 w-3.5" />
          New
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {conversations.length === 0 ? (
          <p className="px-3 py-6 text-center text-xs text-text-muted">
            No conversations yet. Ask your first question!
          </p>
        ) : (
          conversations.map((conv) => {
            const isActive = conv.id === activeConvId;
            const isEditing = editingConvId === conv.id;
            return (
              <div
                key={conv.id}
                className={`group rounded-xl border px-2.5 py-2 transition ${
                  isActive
                    ? "border-accent/40 bg-accent-soft text-text-primary"
                    : "border-transparent hover:bg-[var(--glass-bg-subtle)] text-text-muted hover:text-text-primary"
                }`}
              >
                {isEditing ? (
                  <div className="flex items-center gap-1">
                    <input
                      value={editingTitle}
                      onChange={(e) => setEditingTitle(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") handleRenameSubmit(conv.id);
                        if (e.key === "Escape") setEditingConvId(null);
                      }}
                      autoFocus
                      className="w-full rounded-lg border border-border-token bg-surface px-2 py-1 text-xs text-text-primary focus:outline-none focus:border-accent"
                    />
                    <button
                      type="button"
                      onClick={() => handleRenameSubmit(conv.id)}
                      aria-label="Save title"
                      className="p-1 text-emerald-400 hover:opacity-80 cursor-pointer"
                    >
                      <Check className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => selectConversation(conv.id)}
                      className="min-w-0 flex-1 text-left cursor-pointer"
                    >
                      <div className="flex items-center gap-1.5">
                        <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-70" />
                        <span className="truncate text-xs font-medium">{conv.title}</span>
                      </div>
                      {conv.subject_name && (
                        <span className="mt-1 inline-block truncate max-w-full rounded-full bg-[var(--glass-bg-subtle)] px-2 py-0.5 text-[10px] text-text-muted border border-border-token">
                          {conv.subject_name}
                        </span>
                      )}
                    </button>
                    <div className="flex shrink-0 items-center gap-0.5 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition">
                      <button
                        type="button"
                        onClick={() => {
                          setEditingConvId(conv.id);
                          setEditingTitle(conv.title);
                        }}
                        aria-label={`Rename ${conv.title}`}
                        className="rounded-md p-1 hover:bg-[var(--glass-bg-subtle)] cursor-pointer"
                      >
                        <Pencil className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteConversation(conv.id)}
                        aria-label={`Delete ${conv.title}`}
                        className="rounded-md p-1 text-rose-400 hover:bg-rose-500/15 cursor-pointer"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );

  if (loadingInit) {
    return (
      <div className="glass-surface rounded-3xl p-8 flex items-center justify-center gap-3 text-sm text-text-muted min-h-[60vh]">
        <Loader2 className="h-5 w-5 animate-spin text-accent" />
        Loading AI Academic Mentor…
      </div>
    );
  }

  return (
    <section
      aria-label="AI Academic Mentor"
      className="glass-surface rounded-3xl border border-border-token overflow-hidden flex h-[calc(100vh-7.5rem)] min-h-[560px] max-h-[960px] relative"
    >
      {/* Desktop collapsible history sidebar */}
      <AnimatePresence initial={false}>
        {historyOpenDesktop && (
          <m.aside
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 268, opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={APPLE_SPRING}
            className="hidden md:flex shrink-0 flex-col border-r border-border-token bg-[var(--glass-bg-subtle)] overflow-hidden"
          >
            <div className="w-[268px] h-full">{renderConversationList()}</div>
          </m.aside>
        )}
      </AnimatePresence>

      {/* Mobile conversation history drawer */}
      <AnimatePresence>
        {historyOpenMobile && (
          <div className="fixed inset-0 z-50 flex md:hidden" role="dialog" aria-modal="true" aria-label="Conversation history">
            <m.button
              type="button"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setHistoryOpenMobile(false)}
              className="fixed inset-0 bg-black/55 backdrop-blur-xs"
              aria-label="Close conversation history"
            />
            <m.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={APPLE_SPRING}
              className="relative z-10 flex w-72 max-w-[85vw] flex-col glass-surface border-r border-border-token h-full"
            >
              <div className="flex justify-end p-2 border-b border-border-token">
                <button
                  type="button"
                  onClick={() => setHistoryOpenMobile(false)}
                  aria-label="Close drawer"
                  className="rounded-lg p-1.5 text-text-muted hover:text-text-primary cursor-pointer"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="flex-1 min-h-0">{renderConversationList()}</div>
            </m.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main chat area */}
      <div className="flex flex-1 min-w-0 flex-col">
        {/* Top bar */}
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border-token px-3 sm:px-4 py-2.5 bg-[var(--glass-bg-subtle)]">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setHistoryOpenDesktop((v) => !v)}
              aria-label={historyOpenDesktop ? "Hide chat history" : "Show chat history"}
              className="hidden md:inline-flex rounded-xl p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
            >
              {historyOpenDesktop ? (
                <PanelLeftClose className="h-4 w-4" />
              ) : (
                <PanelLeftOpen className="h-4 w-4" />
              )}
            </button>
            <button
              type="button"
              onClick={() => setHistoryOpenMobile(true)}
              aria-label="Open chat history"
              className="inline-flex md:hidden rounded-xl p-1.5 text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
            >
              <History className="h-4 w-4" />
            </button>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-accent text-white shadow-[0_6px_18px_-6px_var(--accent-glow)]">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2 className="truncate font-display text-sm font-semibold text-text-primary">
                {activeConversation?.title || "AI Academic Mentor"}
              </h2>
              <p className="truncate text-[11px] text-text-muted">
                {canUseGemini && useExternalAi && requestConsent
                  ? `Gemini (${status?.gemini_model}) · Free tier`
                  : "Offline Local Fallback"}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Subject scope"
              value={selectedSubjectId}
              onChange={(e) => handleSubjectChange(e.target.value)}
              className="rounded-xl border border-border-token bg-surface px-2.5 py-1.5 text-xs text-text-primary focus:border-accent focus:outline-none max-w-[160px]"
            >
              <option value="">All subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={String(s.id)}>
                  {s.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Language preference"
              value={languagePref}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="rounded-xl border border-border-token bg-surface px-2.5 py-1.5 text-xs text-text-primary focus:border-accent focus:outline-none"
            >
              {LANGUAGE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            {quota && (
              <span
                title={`Resets at ${quota.reset_at_utc}`}
                className="rounded-full border border-border-token bg-[var(--glass-bg-subtle)] px-2.5 py-1 text-[11px] font-medium text-text-muted"
              >
                {quota.remaining_today}/{quota.daily_limit} left
              </span>
            )}

            <button
              type="button"
              onClick={() => handleNewChat()}
              disabled={isStreaming}
              className="md:hidden inline-flex items-center gap-1 rounded-xl border border-accent/40 bg-accent-soft px-2.5 py-1.5 text-xs font-medium text-text-primary cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              New
            </button>
          </div>
        </header>

        {/* Privacy / consent bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-token/70 px-3 sm:px-4 py-1.5 text-[11px] text-text-muted">
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-1.5 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={useExternalAi && requestConsent}
                disabled={!canUseGemini}
                onChange={(e) => {
                  setUseExternalAi(e.target.checked);
                  setRequestConsent(e.target.checked);
                }}
                className="rounded border-border-token accent-accent"
              />
              <ShieldCheck className="h-3.5 w-3.5 text-accent" />
              <span>
                {canUseGemini
                  ? "Use Gemini (send relevant excerpts & study stats)"
                  : "External AI consent off in Settings — using local fallback"}
              </span>
            </label>
          </div>
          <button
            type="button"
            onClick={handlePreviewContext}
            disabled={previewLoading}
            className="inline-flex items-center gap-1 text-accent hover:underline cursor-pointer"
          >
            <Info className="h-3.5 w-3.5" />
            {previewLoading ? "Checking…" : "What will be shared?"}
          </button>
        </div>

        {/* Context disclosure drawer */}
        <AnimatePresence>
          {contextPreview && (
            <m.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="border-b border-border-token bg-accent-soft/40 px-4 py-2.5 text-xs overflow-hidden"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <p className="font-semibold text-text-primary">
                    Context Shared for This Query (~{contextPreview.input_tokens_est} est. tokens)
                  </p>
                  <p className="text-text-muted">
                    Scope: <strong>{contextPreview.context_disclosure?.subject_scope}</strong> ·{" "}
                    Notes: {contextPreview.context_disclosure?.note_chunks} chunks (
                    {contextPreview.context_disclosure?.retrieval_backend}) · Missing syllabus:{" "}
                    {contextPreview.context_disclosure?.syllabus_missing_topics} · PYQs:{" "}
                    {contextPreview.context_disclosure?.pyq_questions} · Weak concepts:{" "}
                    {contextPreview.context_disclosure?.weak_concepts} · Tasks:{" "}
                    {contextPreview.context_disclosure?.pending_study_tasks} · Due cards:{" "}
                    {contextPreview.context_disclosure?.revision_due_cards}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setContextPreview(null)}
                  className="p-1 text-text-muted hover:text-text-primary cursor-pointer"
                  aria-label="Close context preview"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </m.div>
          )}
        </AnimatePresence>

        {/* Messages viewport */}
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="flex-1 overflow-y-auto px-3 sm:px-6 py-4 space-y-4"
        >
          {error && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-2xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span className="flex-1">{error}</span>
              <button
                type="button"
                onClick={() => setError("")}
                aria-label="Dismiss error"
                className="cursor-pointer hover:opacity-80"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {loadingMessages ? (
            <div className="flex items-center justify-center py-12 text-xs text-text-muted gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-accent" />
              Loading messages…
            </div>
          ) : messages.length === 0 ? (
            <div className="mx-auto max-w-2xl py-8 space-y-6 text-center">
              <div className="space-y-2">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-accent-soft border border-accent/35 text-accent">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h3 className="font-display text-lg font-semibold text-text-primary">
                  Your Personalized Academic Mentor
                </h3>
                <p className="text-xs sm:text-sm text-text-muted">
                  Ask in English, Hindi, or Hinglish. Answers cite your uploaded notes, syllabus gaps, PYQs, and quiz performance — without modifying your records.
                </p>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2 text-left">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] px-4 py-3 text-xs sm:text-sm text-text-primary hover:border-accent/50 hover:bg-accent-soft/50 transition cursor-pointer"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === "user";
              return (
                <article
                  key={msg.id}
                  className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[94%] sm:max-w-[86%] rounded-2xl px-4 py-3 ${
                      isUser
                        ? "bg-accent text-white shadow-[0_8px_24px_-10px_var(--accent-glow)]"
                        : "border border-border-token bg-[var(--glass-bg-subtle)] text-text-primary"
                    }`}
                  >
                    {isUser ? (
                      <p className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</p>
                    ) : (
                      <div className="space-y-2.5">
                        <div className="flex flex-wrap items-center gap-2 text-[10px] font-medium uppercase tracking-wider text-text-muted">
                          <span
                            className={`rounded-full px-2 py-0.5 border ${
                              msg.ai_generated || msg.provider_used === "gemini"
                                ? "border-accent/40 bg-accent-soft text-accent"
                                : "border-amber-500/40 bg-amber-500/10 text-amber-400"
                            }`}
                          >
                            {msg.ai_generated || msg.provider_used === "gemini"
                              ? `Gemini${msg.model_name ? ` · ${msg.model_name}` : ""}`
                              : "Local Fallback (Offline)"}
                          </span>
                          {msg.status === "stopped" && (
                            <span className="rounded-full border border-border-token px-2 py-0.5">
                              Stopped
                            </span>
                          )}
                          {msg.status === "failed" && (
                            <span className="rounded-full border border-rose-500/40 bg-rose-500/10 text-rose-400 px-2 py-0.5">
                              Failed
                            </span>
                          )}
                        </div>

                        {msg.content ? (
                          <MentorMessageContent content={msg.content} />
                        ) : msg.status === "streaming" ? (
                          <div className="flex items-center gap-2 text-xs text-text-muted">
                            <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
                            <span>{streamStage}</span>
                          </div>
                        ) : null}

                        {msg.error_message && (
                          <p className="text-[11px] text-rose-400">{msg.error_message}</p>
                        )}

                        {/* Clickable PDF page citations */}
                        {Array.isArray(msg.citations) && msg.citations.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-1 border-t border-border-token/60">
                            {msg.citations.map((c, idx) => (
                              <button
                                key={`${c.document_id}-${c.page_number}-${idx}`}
                                type="button"
                                onClick={() => setActiveCitation(c)}
                                className="inline-flex items-center gap-1 rounded-full border border-border-token bg-surface/60 px-2.5 py-0.5 text-[11px] text-text-muted hover:border-accent/50 hover:text-text-primary transition cursor-pointer"
                              >
                                <FileText className="h-3 w-3 text-accent" />
                                {c.document_title}, p. {c.page_number}
                              </button>
                            ))}
                          </div>
                        )}

                        {/* Message actions */}
                        {msg.status !== "streaming" && (
                          <div className="flex items-center gap-1 pt-1">
                            <button
                              type="button"
                              onClick={() => handleCopyMessage(msg)}
                              aria-label="Copy response"
                              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
                            >
                              {copiedId === msg.id ? (
                                <>
                                  <Check className="h-3 w-3 text-emerald-400" />
                                  Copied
                                </>
                              ) : (
                                <>
                                  <Copy className="h-3 w-3" />
                                  Copy
                                </>
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() => handleRetry(msg.id)}
                              disabled={isStreaming}
                              aria-label="Retry response"
                              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-text-muted hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer disabled:opacity-50"
                            >
                              <RotateCcw className="h-3 w-3" />
                              Retry
                            </button>
                            {(msg.error_code === "truncated" ||
                              (msg.status === "stopped" && msg.ai_generated)) && (
                              <button
                                type="button"
                                onClick={() => handleContinue(msg)}
                                disabled={isStreaming || !canUseGemini || !requestConsent}
                                aria-label="Continue generating response"
                                className="inline-flex items-center gap-1 rounded-lg border border-accent/40 bg-accent-soft px-2.5 py-1 text-[11px] font-medium text-accent hover:bg-accent/20 transition cursor-pointer disabled:opacity-50"
                              >
                                <Sparkles className="h-3 w-3" />
                                Continue Generating
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </article>
              );
            })
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Composer */}
        <footer className="border-t border-border-token bg-[var(--glass-bg-subtle)] p-3 sm:p-4">
          <div className="mx-auto max-w-4xl flex items-end gap-2">
            <textarea
              ref={textareaRef}
              rows={2}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask in English, Hindi, or Hinglish…"
              aria-label="Message AI Mentor"
              className="flex-1 min-w-0 min-h-[60px] sm:min-h-[48px] resize-none rounded-2xl border border-border-token bg-surface px-3.5 py-2.5 text-sm leading-snug text-text-primary placeholder:text-text-muted focus:border-accent focus:outline-none max-h-44 overflow-y-auto"
            />
            {isStreaming ? (
              <button
                type="button"
                onClick={handleStop}
                aria-label="Stop generating"
                className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-2xl border border-rose-500/40 bg-rose-500/15 px-4 text-xs font-semibold text-rose-300 hover:bg-rose-500/25 transition cursor-pointer"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
                Stop
              </button>
            ) : (
              <button
                type="button"
                onClick={() => handleSend()}
                disabled={!draft.trim()}
                aria-label="Send message"
                className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-2xl bg-accent px-4 text-xs font-semibold text-white shadow-[0_8px_20px_-8px_var(--accent-glow)] hover:opacity-95 transition cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            )}
          </div>
        </footer>
      </div>

      {/* Citation excerpt modal */}
      <AnimatePresence>
        {activeCitation && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center p-4"
            role="dialog"
            aria-modal="true"
            aria-label="Citation excerpt"
          >
            <button
              type="button"
              onClick={() => setActiveCitation(null)}
              className="fixed inset-0 bg-black/55 backdrop-blur-xs"
              aria-label="Close citation dialog"
            />
            <m.div
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96 }}
              transition={APPLE_SPRING}
              className="relative z-10 w-full max-w-lg glass-surface rounded-3xl border border-border-token p-5 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-sm font-semibold text-text-primary flex items-center gap-2">
                    <BookOpen className="h-4 w-4 text-accent" />
                    {activeCitation.document_title}
                  </h3>
                  <p className="text-xs text-text-muted">
                    Page {activeCitation.page_number} · Relevance score: {activeCitation.score}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveCitation(null)}
                  className="rounded-lg p-1 text-text-muted hover:text-text-primary cursor-pointer"
                  aria-label="Close"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <p className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-3 text-xs leading-relaxed text-text-primary">
                {activeCitation.excerpt}
              </p>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setActiveCitation(null);
                    navigate("/dashboard/materials");
                  }}
                  className="rounded-xl border border-accent/40 bg-accent-soft px-3 py-1.5 text-xs font-medium text-text-primary hover:bg-accent/25 transition cursor-pointer"
                >
                  Open Study Materials
                </button>
                <button
                  type="button"
                  onClick={() => setActiveCitation(null)}
                  className="rounded-xl border border-border-token px-3 py-1.5 text-xs text-text-muted hover:text-text-primary cursor-pointer"
                >
                  Close
                </button>
              </div>
            </m.div>
          </div>
        )}
      </AnimatePresence>
    </section>
  );
}
