"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  ExternalLink,
  FileText,
  History,
  MessageSquarePlus,
  RefreshCw,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { TechnicalDetails } from "@/components/ui/technical-details";
import { cn } from "@/lib/utils";
import {
  SUGGESTED_QUESTIONS,
  createConversation,
  deleteConversation,
  fetchAIStatus,
  getConversation,
  getDocumentDetail,
  ingestDocuments,
  listConversations,
  listDocuments,
  sendChatMessage,
} from "@/services/ai-api";
import type {
  AIStatusResponse,
  ConversationSummary,
  DocumentDetailResponse,
  DocumentSummary,
  MessageResponse,
} from "@/types/ai";

const ACTIVE_CONV_STORAGE_KEY = "nexora.ai.activeConversationId";

function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function getPersistedConversationId(): string | null {
  if (typeof window === "undefined") return null;
  const fromUrl = new URLSearchParams(window.location.search).get("conversation");
  if (fromUrl) return fromUrl;
  try {
    return window.localStorage.getItem(ACTIVE_CONV_STORAGE_KEY);
  } catch {
    return null;
  }
}

function persistConversationId(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) {
      window.localStorage.setItem(ACTIVE_CONV_STORAGE_KEY, id);
    } else {
      window.localStorage.removeItem(ACTIVE_CONV_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
  const url = new URL(window.location.href);
  if (id) {
    url.searchParams.set("conversation", id);
  } else {
    url.searchParams.delete("conversation");
  }
  window.history.replaceState({}, "", url.toString());
}

function modelBadge(info: { model_class: string; model_id: string; is_development_placeholder: boolean }) {
  if (info.is_development_placeholder || info.model_class === "fake") {
    return <Badge variant="warning">Mock / Placeholder · {info.model_id}</Badge>;
  }
  if (info.model_class === "local") {
    return <Badge variant="success">Local Model · {info.model_id}</Badge>;
  }
  return <Badge variant="info">Hosted Model · {info.model_id}</Badge>;
}

function statusBadge(status: MessageResponse["status"]) {
  if (status === "abstained") return <Badge variant="warning">Abstained</Badge>;
  if (status === "needs_clarification") return <Badge variant="info">Needs Clarification</Badge>;
  if (status === "error") return <Badge variant="danger">Error</Badge>;
  return null;
}

function verificationBadge(verification?: MessageResponse["verification"]) {
  if (!verification) return null;
  if (verification.overall_status === "verified" && verification.checks_run > 0) {
    return (
      <Badge variant="success">
        Verified ({verification.checks_passed}/{verification.checks_run})
      </Badge>
    );
  }
  if (verification.overall_status === "partially_supported") {
    return <Badge variant="warning">Partially Supported</Badge>;
  }
  if (verification.overall_status === "unsupported") {
    return <Badge variant="danger">Unsupported</Badge>;
  }
  if (verification.overall_status === "not_verifiable") {
    return <Badge variant="muted">Unverified Interpretation</Badge>;
  }
  return null;
}

function formatReadableFactRows(ev: {
  source_module?: string | null;
  evidence_kind?: string | null;
  currency?: string | null;
  units?: string | null;
  facts?: Record<string, unknown>;
}): Array<{ label: string; value: string }> {
  const f = ev.facts ?? {};
  const rows: Array<{ label: string; value: string }> = [];
  const push = (label: string, key: string) => {
    if (!(key in f)) return;
    const raw = f[key];
    const val = raw === null ? "Incomplete / null" : String(raw);
    rows.push({ label, value: val });
  };
  if (ev.evidence_kind === "forecast_estimate") {
    push("Series / SKU", "sku");
    push("Model", "selected_model");
    push("Model", "model_name");
    push("Horizon", "horizon_months");
    push("Data Status", "data_status");
    const pts = f.points ?? f.forecast_points;
    if (Array.isArray(pts) && pts.length > 0 && typeof pts[0] === "object" && pts[0] !== null) {
      const first = pts[0] as Record<string, unknown>;
      const m = String(first.target_month ?? first.period ?? first.ds ?? "");
      const v = String(first.predicted_value ?? first.forecast ?? first.yhat ?? "");
      const lo = first.lower_80 ?? first.pi_lower;
      const hi = first.upper_80 ?? first.pi_upper;
      rows.push({
        label: `Next Month (${m})`,
        value: `${v}${lo !== undefined && hi !== undefined ? ` [80%: ${String(lo)}–${String(hi)}]` : ""}`,
      });
    }
  } else if (ev.source_module === "supplyiq" || ev.evidence_kind === "point_in_time_snapshot") {
    push("SKU", "sku");
    push("On Hand", "on_hand");
    push("Avg Cost", "avg_cost");
    push("Inventory Value", "inventory_value");
    push("Known Valuation", "known_valuation");
    push("Complete Valuation", "complete_valuation");
    push("Status", "stock_status");
  } else if (ev.source_module === "profitpilot" || ev.source_module === "neurobiz") {
    push("Revenue", "revenue");
    push("COGS", "cogs");
    push("Gross Profit", "gross_profit");
    push("Operating Expenses", "operating_expenses");
    push("Net Profit (Pre-Tax)", "net_profit_pre_tax");
    push("Receivables Open", "receivables_open");
    push("Payables Open", "payables_open");
  }
  if (ev.currency && rows.length > 0) rows.push({ label: "Currency", value: ev.currency });
  if (ev.units && rows.length > 0) rows.push({ label: "Units", value: ev.units });
  return rows;
}

function MessageBubble({
  message,
  isSelected,
  onSelect,
  onClarificationPick,
}: {
  message: MessageResponse;
  isSelected: boolean;
  onSelect: () => void;
  onClarificationPick?: (option: string) => void;
}) {
  const isUser = message.role === "user";

  return (
    <div
      className={cn("flex gap-3", isUser ? "justify-end" : "justify-start")}
      data-testid={`message-${message.role}`}
    >
      {!isUser ? (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-100 text-brand-700 dark:bg-blue-950/60 dark:text-blue-300">
          <Bot className="h-4 w-4" aria-hidden="true" />
        </div>
      ) : null}

      <div
        onClick={!isUser ? onSelect : undefined}
        className={cn(
          "max-w-[88%] rounded-xl border px-4 py-3 text-sm sm:max-w-[80%]",
          isUser
            ? "border-brand-600 bg-brand-600 text-white dark:border-blue-600 dark:bg-blue-600"
            : cn(
                "cursor-pointer border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100",
                isSelected && "ring-2 ring-brand-500/40"
              )
        )}
      >
        <div className="mb-1.5 flex flex-wrap items-center gap-2 text-[11px]">
          <span
            className={cn(
              "font-semibold",
              isUser ? "text-blue-50" : "text-slate-700 dark:text-slate-200"
            )}
          >
            {isUser ? "You" : "Nexora AI"}
          </span>
          {!isUser && message.model_info ? modelBadge(message.model_info) : null}
          {!isUser ? statusBadge(message.status) : null}
          {!isUser ? verificationBadge(message.verification) : null}
          <span className={cn(isUser ? "text-blue-100" : "text-slate-400 dark:text-slate-500")}>
            {formatTimestamp(message.created_at)}
          </span>
        </div>

        <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>

        {!isUser &&
        message.status === "needs_clarification" &&
        message.clarification_options &&
        message.clarification_options.length > 0 ? (
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {message.clarification_options.map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onClarificationPick?.(opt);
                }}
                className="rounded-md border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-800 transition hover:bg-brand-100 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-200 dark:hover:bg-blue-900/60"
              >
                {opt}
              </button>
            ))}
          </div>
        ) : null}

        {!isUser && message.evidence.length > 0 ? (
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            {message.evidence.map((ev) => (
              <Badge key={ev.id} variant="muted" className="font-mono text-[10px]">
                {ev.id}
              </Badge>
            ))}
          </div>
        ) : null}

        {!isUser && message.model_info ? (
          <p className="mt-2 text-[10px] text-slate-400 dark:text-slate-500">
            Prompt <span className="font-mono">{message.model_info.prompt_version}</span>
            {typeof message.model_info.latency_ms === "number"
              ? ` · ${message.model_info.latency_ms} ms`
              : ""}
            {typeof message.model_info.prompt_tokens === "number"
              ? ` · ${message.model_info.prompt_tokens}→${message.model_info.completion_tokens ?? 0} tok`
              : ""}
          </p>
        ) : null}

        {!isUser && message.limitations.length > 0 ? (
          <ul className="mt-2 space-y-0.5 border-t border-slate-100 pt-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
            {message.limitations.slice(0, 4).map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
        ) : null}
      </div>

      {isUser ? (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
          <User className="h-4 w-4" aria-hidden="true" />
        </div>
      ) : null}
    </div>
  );
}

export function NexoraAIView() {
  const [status, setStatus] = React.useState<AIStatusResponse | null>(null);
  const [conversations, setConversations] = React.useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [activeTitle, setActiveTitle] = React.useState<string>("New conversation");
  const [messages, setMessages] = React.useState<MessageResponse[]>([]);
  const [selectedAssistantId, setSelectedAssistantId] = React.useState<string | null>(null);

  const [draft, setDraft] = React.useState("");
  const [validationError, setValidationError] = React.useState<string | null>(null);

  const [loadingInit, setLoadingInit] = React.useState(true);
  const [loadingThread, setLoadingThread] = React.useState(false);
  const [sending, setSending] = React.useState(false);
  const [creating, setCreating] = React.useState(false);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [sendError, setSendError] = React.useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = React.useState<string | null>(null);
  const [showMobileHistory, setShowMobileHistory] = React.useState(false);
  const [retryTick, setRetryTick] = React.useState(0);
  const [rightTab, setRightTab] = React.useState<"citations" | "documents">("citations");
  const [documents, setDocuments] = React.useState<DocumentSummary[]>([]);
  const [selectedDocDetail, setSelectedDocDetail] = React.useState<DocumentDetailResponse | null>(
    null
  );
  const [loadingDocs, setLoadingDocs] = React.useState(false);
  const [ingestingDocs, setIngestingDocs] = React.useState(false);
  const [docsError, setDocsError] = React.useState<string | null>(null);

  const messagesEndRef = React.useRef<HTMLDivElement | null>(null);

  const refreshConversationList = React.useCallback(async () => {
    const listRes = await listConversations(1, 30);
    setConversations(listRes.items);
    return listRes.items;
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    setLoadingInit(true);
    setLoadError(null);

    Promise.all([fetchAIStatus(controller.signal), listConversations(1, 30, controller.signal)])
      .then(async ([statusRes, listRes]) => {
        setStatus(statusRes);
        setConversations(listRes.items);

        const savedId = getPersistedConversationId();
        const candidateId =
          savedId && listRes.items.some((c) => c.id === savedId)
            ? savedId
            : listRes.items[0]?.id ?? null;

        if (candidateId) {
          const detail = await getConversation(candidateId, controller.signal);
          setActiveId(detail.id);
          setActiveTitle(detail.title);
          setMessages(detail.messages);
          const lastAsst = [...detail.messages].reverse().find((m) => m.role === "assistant");
          setSelectedAssistantId(lastAsst?.id ?? null);
          persistConversationId(detail.id);
        } else {
          setActiveId(null);
          setActiveTitle("New conversation");
          setMessages([]);
          setSelectedAssistantId(null);
          persistConversationId(null);
        }
        setLoadingInit(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setLoadError(
          err instanceof Error ? err.message : "Failed to connect to Nexora AI backend."
        );
        setLoadingInit(false);
      });

    return () => controller.abort();
  }, [retryTick]);

  const loadDocumentLibrary = React.useCallback(async (signal?: AbortSignal) => {
    setLoadingDocs(true);
    setDocsError(null);
    try {
      const resp = await listDocuments(undefined, signal);
      setDocuments(resp.items);
    } catch (err: unknown) {
      if (signal?.aborted) return;
      setDocsError(err instanceof Error ? err.message : "Failed to load document library.");
    } finally {
      if (!signal?.aborted) {
        setLoadingDocs(false);
      }
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    void loadDocumentLibrary(controller.signal);
    return () => controller.abort();
  }, [loadDocumentLibrary, retryTick]);

  const handleInspectDocument = async (docCode: string) => {
    setRightTab("documents");
    setDocsError(null);
    try {
      const detail = await getDocumentDetail(docCode);
      setSelectedDocDetail(detail);
    } catch (err: unknown) {
      setDocsError(err instanceof Error ? err.message : "Failed to load document passages.");
    }
  };

  const handleReindexDocuments = async () => {
    setIngestingDocs(true);
    setDocsError(null);
    try {
      await ingestDocuments(false);
      await loadDocumentLibrary();
      const freshStatus = await fetchAIStatus();
      setStatus(freshStatus);
    } catch (err: unknown) {
      setDocsError(err instanceof Error ? err.message : "Document ingestion failed.");
    } finally {
      setIngestingDocs(false);
    }
  };

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, sending]);

  const inspectedMessage = React.useMemo(() => {
    const found = messages.find((m) => m.id === selectedAssistantId && m.role === "assistant");
    if (found) return found;
    return [...messages].reverse().find((m) => m.role === "assistant") ?? null;
  }, [messages, selectedAssistantId]);

  const handleSelectConversation = async (id: string) => {
    setLoadingThread(true);
    setSendError(null);
    setLastFailedMessage(null);
    setShowMobileHistory(false);
    try {
      const detail = await getConversation(id);
      setActiveId(detail.id);
      setActiveTitle(detail.title);
      setMessages(detail.messages);
      const lastAsst = [...detail.messages].reverse().find((m) => m.role === "assistant");
      setSelectedAssistantId(lastAsst?.id ?? null);
      persistConversationId(detail.id);
    } catch (err: unknown) {
      setSendError(err instanceof Error ? err.message : "Unable to load selected conversation.");
    } finally {
      setLoadingThread(false);
    }
  };

  const handleNewConversation = async () => {
    setCreating(true);
    setSendError(null);
    setValidationError(null);
    setLastFailedMessage(null);
    setShowMobileHistory(false);
    try {
      const created = await createConversation();
      setActiveId(created.id);
      setActiveTitle(created.title);
      setMessages([]);
      setSelectedAssistantId(null);
      persistConversationId(created.id);
      await refreshConversationList();
    } catch (err: unknown) {
      setSendError(err instanceof Error ? err.message : "Unable to create a new conversation.");
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteConversation = async (id: string, event: React.MouseEvent) => {
    event.stopPropagation();
    setSendError(null);
    try {
      await deleteConversation(id);
      const remaining = await refreshConversationList();
      if (activeId === id) {
        const nextId = remaining[0]?.id ?? null;
        if (nextId) {
          await handleSelectConversation(nextId);
        } else {
          setActiveId(null);
          setActiveTitle("New conversation");
          setMessages([]);
          setSelectedAssistantId(null);
          persistConversationId(null);
        }
      }
    } catch (err: unknown) {
      setSendError(err instanceof Error ? err.message : "Unable to delete conversation.");
    }
  };

  const submitMessage = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned) {
      setValidationError("Please enter a question before sending.");
      return;
    }
    setValidationError(null);
    setSendError(null);
    setLastFailedMessage(null);
    setSending(true);
    try {
      const res = await sendChatMessage({
        conversationId: activeId,
        message: cleaned,
        coordinatorMode: "coordinated",
      });
      setActiveId(res.conversation_id);
      setActiveTitle(res.conversation_title);
      persistConversationId(res.conversation_id);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setSelectedAssistantId(res.assistant_message.id);
      setDraft("");
      await refreshConversationList();
    } catch (err: unknown) {
      setSendError(
        err instanceof Error ? err.message : "Message failed — check configured LLM provider."
      );
      setLastFailedMessage(cleaned);
    } finally {
      setSending(false);
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitMessage(draft);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitMessage(draft);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Nexora AI"
        description="Ask questions about revenue, inventory, demand forecasts, or supplier policies—backed by traceable evidence and citations."
        badges={
          <>
            {status ? (
              modelBadge(status)
            ) : (
              <Badge variant="muted">Connecting</Badge>
            )}
            <Badge variant={status?.rag_connected ? "info" : "muted"}>
              {status?.rag_connected
                ? `${documents.filter((d) => d.index_status === "indexed").length} Indexed Docs`
                : "Evidence Tools"}
            </Badge>
          </>
        }
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              className="lg:hidden"
              onClick={() => setShowMobileHistory((v) => !v)}
            >
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              History ({conversations.length})
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => void handleNewConversation()}
              disabled={creating}
            >
              <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
              {creating ? "Creating..." : "New chat"}
            </Button>
          </div>
        }
      />

      {status && status.is_development_placeholder ? (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <p>{status.note}</p>
        </div>
      ) : status ? (
        <TechnicalDetails
          summaryLabel="Data Information · Evidence-verified assistant"
          badges={
            <Badge variant="muted">Ref {status.reference_date}</Badge>
          }
        >
          <p>{status.note}</p>
          <p className="mt-1">
            Model: <span className="font-mono">{status.model_id}</span> · Provider:{" "}
            <span className="font-mono">{status.provider}</span>
            {status.prompt_version ? (
              <>
                {" "}
                · Prompt: <span className="font-mono">{status.prompt_version}</span>
              </>
            ) : null}
          </p>
        </TechnicalDetails>
      ) : null}

      {loadError ? (
        <ErrorState
          title="Unable to reach Nexora AI API"
          message={loadError}
          hint="Ensure FastAPI (localhost:8000) and PostgreSQL are running, then click Retry."
          onRetry={() => setRetryTick((t) => t + 1)}
        />
      ) : loadingInit ? (
        <LoadingState message="Loading persisted Nexora AI conversations from PostgreSQL..." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)_340px]">
          {/* Conversation sidebar */}
          <Card
            className={cn(
              "flex min-h-[320px] max-h-[760px] flex-col lg:h-[calc(100vh-225px)]",
              !showMobileHistory && "hidden lg:flex"
            )}
          >
            <CardHeader className="border-b border-slate-200 pb-3 dark:border-slate-800">
              <div className="flex items-center justify-between gap-2">
                <CardTitle className="text-sm">Conversations</CardTitle>
                <Badge variant="muted">{conversations.length}</Badge>
              </div>
              <CardDescription className="text-xs">Persisted in PostgreSQL</CardDescription>
            </CardHeader>
            <CardContent className="flex-1 overflow-y-auto p-2">
              {conversations.length === 0 ? (
                <p className="p-3 text-xs text-slate-500 dark:text-slate-400">
                  No conversations yet. Start one above or pick a starter question.
                </p>
              ) : (
                <ul className="space-y-1">
                  {conversations.map((conv) => {
                    const selected = conv.id === activeId;
                    return (
                      <li key={conv.id}>
                        <div
                          role="button"
                          tabIndex={0}
                          onClick={() => void handleSelectConversation(conv.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              void handleSelectConversation(conv.id);
                            }
                          }}
                          className={cn(
                            "group flex cursor-pointer items-start justify-between gap-2 rounded-lg border px-3 py-2.5 text-left transition",
                            selected
                              ? "border-brand-200 bg-brand-50 text-brand-900 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-100"
                              : "border-transparent hover:bg-slate-100 dark:hover:bg-slate-800/70"
                          )}
                        >
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-xs font-medium">{conv.title}</p>
                            <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                              {conv.message_count} msg{conv.message_count === 1 ? "" : "s"} ·{" "}
                              {formatTimestamp(conv.updated_at)}
                            </p>
                          </div>
                          <button
                            type="button"
                            aria-label={`Delete conversation ${conv.title}`}
                            onClick={(e) => void handleDeleteConversation(conv.id, e)}
                            className="rounded p-1 text-slate-400 opacity-70 transition hover:bg-rose-100 hover:text-rose-700 hover:opacity-100 dark:hover:bg-rose-950 dark:hover:text-rose-300"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </CardContent>
          </Card>

          {/* Main chat column */}
          <Card className="flex min-h-[540px] max-h-[760px] flex-col lg:h-[calc(100vh-225px)]">
            <CardHeader className="border-b border-slate-200 pb-3 dark:border-slate-800">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <CardTitle className="truncate text-sm">{activeTitle}</CardTitle>
                  <CardDescription className="text-xs">
                    {status
                      ? `Provider: ${status.provider} · Model: ${status.model_id} · Ref: ${status.reference_date}`
                      : "Synthetic Bluebird Stationers workspace"}
                  </CardDescription>
                </div>
                {status?.prompt_version ? (
                  <Badge variant="muted" className="font-mono text-[10px]">
                    {status.prompt_version}
                  </Badge>
                ) : null}
              </div>
            </CardHeader>

            <CardContent className="flex-1 space-y-4 overflow-y-auto p-4">
              {loadingThread ? (
                <LoadingState message="Loading conversation messages..." />
              ) : messages.length === 0 ? (
                <div className="space-y-4">
                  <EmptyState
                    title="Ask a grounded business question"
                    description="Answers use exact retrieved facts from ProfitPilot, SupplyIQ, NeuroBiz, and Nexora Pulse. Click any reply to inspect its source evidence."
                  />
                  <div className="grid gap-2 sm:grid-cols-2">
                    {SUGGESTED_QUESTIONS.map((item) => (
                      <button
                        key={item.module}
                        type="button"
                        onClick={() => void submitMessage(item.prompt)}
                        disabled={sending}
                        className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-brand-300 hover:bg-brand-50/50 dark:border-slate-700 dark:bg-slate-900/60 dark:hover:border-blue-700 dark:hover:bg-blue-950/30"
                      >
                        <div className="mb-1 flex items-center justify-between gap-2">
                          <Badge variant="info">{item.module}</Badge>
                          <span className="font-mono text-[10px] text-slate-400">{item.route}</span>
                        </div>
                        <p className="text-xs text-slate-700 dark:text-slate-200">{item.prompt}</p>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <>
                  {messages.map((msg) => (
                    <MessageBubble
                      key={msg.id}
                      message={msg}
                      isSelected={inspectedMessage?.id === msg.id}
                      onSelect={() => setSelectedAssistantId(msg.id)}
                      onClarificationPick={(opt) => void submitMessage(opt)}
                    />
                  ))}
                  {sending ? (
                    <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                      <Bot className="h-4 w-4 animate-pulse text-brand-600" aria-hidden="true" />
                      <span>Retrieving evidence &amp; querying {status?.model_id ?? "LLM"}…</span>
                    </div>
                  ) : null}
                  <div ref={messagesEndRef} />
                </>
              )}
            </CardContent>

            {sendError ? (
              <div
                role="alert"
                className="mx-4 mb-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">LLM provider request failed</p>
                  <p className="mt-0.5 break-words">{sendError}</p>
                </div>
                {lastFailedMessage ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void submitMessage(lastFailedMessage)}
                    disabled={sending}
                  >
                    Retry
                  </Button>
                ) : null}
              </div>
            ) : null}

            <form
              onSubmit={handleFormSubmit}
              className="border-t border-slate-200 p-3 dark:border-slate-800"
            >
              <div className="flex items-end gap-2">
                <div className="flex-1">
                  <label htmlFor="nexora-ai-input" className="sr-only">
                    Ask a business question
                  </label>
                  <textarea
                    id="nexora-ai-input"
                    rows={2}
                    value={draft}
                    maxLength={2000}
                    onChange={(e) => {
                      setDraft(e.target.value);
                      if (validationError) setValidationError(null);
                    }}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask about October profit, low stock, BB-SPC-021, or BB-PEN-001 forecast…"
                    className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                  {validationError ? (
                    <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">
                      {validationError}
                    </p>
                  ) : null}
                </div>
                <Button type="submit" disabled={sending || !draft.trim()}>
                  <Send className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  Send
                </Button>
              </div>
            </form>
          </Card>

          {/* Source citations & Document Library panel */}
          <Card className="flex min-h-[380px] max-h-[760px] flex-col lg:h-[calc(100vh-225px)]">
            <CardHeader className="border-b border-slate-200 pb-3 dark:border-slate-800">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-0.5 dark:bg-slate-800">
                  <button
                    type="button"
                    onClick={() => setRightTab("citations")}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition",
                      rightTab === "citations"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-slate-100"
                        : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
                    )}
                  >
                    <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                    Citations ({inspectedMessage?.evidence.length ?? 0})
                  </button>
                  <button
                    type="button"
                    onClick={() => setRightTab("documents")}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition",
                      rightTab === "documents"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-slate-100"
                        : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
                    )}
                  >
                    <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                    Documents ({documents.length})
                  </button>
                </div>
              </div>
              <CardDescription className="text-xs">
                {rightTab === "citations"
                  ? "Retrieved evidence & document passages behind the selected reply"
                  : "Bluebird Stationers synthetic corpus indexed in PostgreSQL + pgvector"}
              </CardDescription>
            </CardHeader>
            <CardContent className="flex-1 space-y-3 overflow-y-auto p-3 text-xs text-slate-600 dark:text-slate-300">
              {rightTab === "citations" ? (
                !inspectedMessage ||
                (inspectedMessage.evidence.length === 0 && inspectedMessage.claims.length === 0) ? (
                  <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-950/60">
                    <p className="font-medium text-slate-800 dark:text-slate-200">
                      No structured evidence attached
                    </p>
                    <p className="mt-1 leading-relaxed text-slate-500 dark:text-slate-400">
                      Ask a business or policy question to inspect ProfitPilot, SupplyIQ, NeuroBiz,
                      Nexora Pulse, or Document RAG citations here.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {inspectedMessage.verification ? (
                      <div className="space-y-1.5 rounded-lg border border-slate-200 bg-white p-2.5 dark:border-slate-700 dark:bg-slate-900">
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="font-semibold text-slate-800 dark:text-slate-100">
                            Verification ({inspectedMessage.verification.verifier_version})
                          </span>
                          <Badge
                            variant={
                              inspectedMessage.verification.overall_status === "verified"
                                ? "success"
                                : inspectedMessage.verification.overall_status === "unsupported"
                                  ? "danger"
                                  : "warning"
                            }
                          >
                            {inspectedMessage.verification.overall_status}
                          </Badge>
                        </div>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          Checks: {inspectedMessage.verification.checks_passed} passed /{" "}
                          {inspectedMessage.verification.checks_failed} failed
                          {inspectedMessage.verification.repair_attempted
                            ? " · Repair attempted"
                            : ""}
                        </p>
                        {inspectedMessage.verification.warnings.length > 0 ? (
                          <p className="text-[11px] text-amber-700 dark:text-amber-300">
                            {inspectedMessage.verification.warnings[0]}
                          </p>
                        ) : null}
                      </div>
                    ) : null}

                    {inspectedMessage.execution_trace ? (
                      <details className="rounded-lg border border-slate-200 bg-white/80 p-2.5 text-[11px] dark:border-slate-700 dark:bg-slate-900/70">
                        <summary className="cursor-pointer font-semibold text-slate-800 dark:text-slate-100">
                          Execution Trace (
                          {String(inspectedMessage.execution_trace.mode_label ?? "E3_COORDINATED")})
                        </summary>
                        <div className="mt-2 space-y-1 text-slate-600 dark:text-slate-300">
                          <p>
                            Analysts:{" "}
                            {Array.isArray(inspectedMessage.execution_trace.components_run)
                              ? inspectedMessage.execution_trace.components_run.join(", ")
                              : "none"}
                          </p>
                          <p>
                            Tool calls: {String(inspectedMessage.execution_trace.call_count ?? 0)} ·{" "}
                            {String(inspectedMessage.execution_trace.total_latency_ms ?? 0)} ms
                          </p>
                          {Array.isArray(inspectedMessage.execution_trace.partial_warnings) &&
                          inspectedMessage.execution_trace.partial_warnings.length > 0 ? (
                            <p className="text-amber-700 dark:text-amber-300">
                              Partial:{" "}
                              {inspectedMessage.execution_trace.partial_warnings.join("; ")}
                            </p>
                          ) : null}
                        </div>
                      </details>
                    ) : null}

                    {inspectedMessage.claims.length > 0 ? (
                      <details className="rounded-lg border border-slate-200 bg-white/80 p-2.5 dark:border-slate-700 dark:bg-slate-900/70">
                        <summary className="cursor-pointer font-semibold text-slate-800 dark:text-slate-100">
                          Claims ({inspectedMessage.claims.length})
                        </summary>
                        <ul className="mt-2 space-y-1.5">
                          {inspectedMessage.claims.map((cl) => (
                            <li
                              key={cl.claim_index}
                              className="rounded border border-slate-200 bg-slate-50 p-2 text-[11px] dark:border-slate-700 dark:bg-slate-950"
                            >
                              <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                                <span className="font-mono text-[10px] text-slate-500">
                                  {cl.category ?? cl.support}
                                </span>
                                <Badge
                                  variant={
                                    cl.verification_status === "verified"
                                      ? "success"
                                      : cl.verification_status === "unsupported"
                                        ? "danger"
                                        : "warning"
                                  }
                                >
                                  {cl.verification_status ?? cl.support}
                                </Badge>
                              </div>
                              <p className="text-slate-700 dark:text-slate-200">{cl.claim_text}</p>
                              {cl.reason ? (
                                <p className="mt-0.5 text-[10px] text-rose-600 dark:text-rose-400">
                                  {cl.reason}
                                </p>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}

                    {inspectedMessage.evidence.map((ev) => {
                      const docTitle =
                        typeof ev.facts?.title === "string" ? ev.facts.title : null;
                      const docVersion =
                        typeof ev.facts?.version === "string" ? ev.facts.version : null;
                      const docCode =
                        typeof ev.facts?.doc_code === "string" ? ev.facts.doc_code : null;
                      const docPassage =
                        typeof ev.facts?.passage === "string" ? ev.facts.passage : null;
                      const factRows = docPassage ? [] : formatReadableFactRows(ev);
                      return (
                        <div
                          key={ev.id}
                          className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-950/50"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-1.5">
                            <Badge variant="info" className="font-mono text-[10px]">
                              {ev.id}
                            </Badge>
                            <Badge
                              variant={
                                ev.data_status === "incomplete" ||
                                ev.data_status === "insufficient_data"
                                  ? "warning"
                                  : ev.data_status === "empty"
                                    ? "muted"
                                    : "success"
                              }
                            >
                              {ev.data_status ?? ev.evidence_type}
                            </Badge>
                          </div>
                          <div>
                            <p className="font-semibold text-slate-800 dark:text-slate-100">
                              {docTitle
                                ? `${docTitle}${docVersion ? ` (v${docVersion})` : ""}`
                                : `${ev.source_module ?? "module"} · ${ev.source_id}`}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                              {ev.source_id} · {ev.locator}
                            </p>
                          </div>
                          {docPassage ? (
                            <blockquote className="rounded border-l-2 border-brand-500 bg-white/80 px-2.5 py-2 text-[11px] leading-relaxed text-slate-700 dark:bg-slate-900/70 dark:text-slate-200">
                              {docPassage}
                            </blockquote>
                          ) : factRows.length > 0 ? (
                            <dl className="grid grid-cols-2 gap-x-2 gap-y-1 rounded border border-slate-200 bg-white/80 p-2 text-[11px] dark:border-slate-700 dark:bg-slate-900/70">
                              {factRows.map((row) => (
                                <React.Fragment key={`${row.label}-${row.value}`}>
                                  <dt className="text-slate-500 dark:text-slate-400">
                                    {row.label}
                                  </dt>
                                  <dd className="text-right font-mono text-slate-800 dark:text-slate-100">
                                    {row.value}
                                  </dd>
                                </React.Fragment>
                              ))}
                            </dl>
                          ) : null}
                          {ev.limitations && ev.limitations.length > 0 ? (
                            <p className="text-[10px] text-slate-500 dark:text-slate-400">
                              Note: {ev.limitations[0]}
                            </p>
                          ) : null}
                          <div className="flex flex-wrap items-center gap-3">
                            {docCode ? (
                              <button
                                type="button"
                                onClick={() => void handleInspectDocument(docCode)}
                                className="inline-flex items-center gap-1 text-[11px] font-medium text-brand-700 hover:underline dark:text-blue-300"
                              >
                                View in Document Library
                              </button>
                            ) : ev.navigation_url ? (
                              <Link
                                href={ev.navigation_url}
                                className="inline-flex items-center gap-1 text-[11px] font-medium text-brand-700 hover:underline dark:text-blue-300"
                              >
                                Open {ev.navigation_url}
                                <ExternalLink className="h-3 w-3" aria-hidden="true" />
                              </Link>
                            ) : null}
                          </div>
                          {ev.facts && Object.keys(ev.facts).length > 0 ? (
                            <details className="text-[11px]">
                              <summary className="cursor-pointer font-medium text-slate-600 dark:text-slate-300">
                                Raw evidence JSON
                              </summary>
                              <pre className="mt-1.5 max-h-40 overflow-auto rounded bg-slate-900 p-2 font-mono text-[10px] text-slate-100">
                                {JSON.stringify(ev.facts, null, 2)}
                              </pre>
                            </details>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                )
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">
                      {status?.embedding_model
                        ? `${status.embedding_model} (${status.embedding_dim ?? 1024}d)`
                        : "Hybrid pgvector + BM25"}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={ingestingDocs}
                      onClick={() => void handleReindexDocuments()}
                    >
                      <RefreshCw
                        className={cn("mr-1.5 h-3 w-3", ingestingDocs && "animate-spin")}
                        aria-hidden="true"
                      />
                      {ingestingDocs ? "Indexing..." : "Index Corpus"}
                    </Button>
                  </div>
                  {docsError ? (
                    <div className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-[11px] text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200">
                      {docsError}
                    </div>
                  ) : null}
                  {loadingDocs ? (
                    <p className="text-xs text-slate-500">Loading documents...</p>
                  ) : documents.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-950/60">
                      <p className="font-medium text-slate-800 dark:text-slate-200">
                        No documents indexed yet
                      </p>
                      <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                        Click Index Corpus above to ingest the synthetic Bluebird Stationers
                        documents.
                      </p>
                    </div>
                  ) : (
                    <ul className="space-y-2">
                      {documents.map((doc) => (
                        <li
                          key={doc.id}
                          className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-700 dark:bg-slate-950/50"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <p className="font-semibold text-slate-800 dark:text-slate-100">
                                {doc.title}
                              </p>
                              <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                                {doc.doc_code} · v{doc.version} · {doc.page_count} pg ·{" "}
                                {doc.chunk_count} chunks
                              </p>
                            </div>
                            <Badge
                              variant={doc.index_status === "indexed" ? "success" : "warning"}
                            >
                              {doc.index_status}
                            </Badge>
                          </div>
                          <button
                            type="button"
                            onClick={() => void handleInspectDocument(doc.doc_code)}
                            className="mt-1.5 text-[11px] font-medium text-brand-700 hover:underline dark:text-blue-300"
                          >
                            Inspect passages
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                  {selectedDocDetail ? (
                    <div className="space-y-2 rounded-lg border border-brand-200 bg-white p-2.5 dark:border-blue-800 dark:bg-slate-900">
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-semibold text-slate-800 dark:text-slate-100">
                          {selectedDocDetail.document.doc_code} Passages
                        </p>
                        <button
                          type="button"
                          onClick={() => setSelectedDocDetail(null)}
                          className="text-[11px] text-slate-500 hover:underline"
                        >
                          Close
                        </button>
                      </div>
                      <div className="max-h-56 space-y-2 overflow-y-auto">
                        {selectedDocDetail.chunks.map((chunk) => (
                          <div
                            key={chunk.chunk_ref}
                            className="rounded border border-slate-200 bg-slate-50 p-2 text-[11px] dark:border-slate-700 dark:bg-slate-950"
                          >
                            <p className="font-mono text-[10px] text-slate-500">
                              {chunk.chunk_ref} · {chunk.locator} · {chunk.token_count} tok
                            </p>
                            <p className="mt-1 leading-relaxed text-slate-700 dark:text-slate-200">
                              {chunk.content}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
