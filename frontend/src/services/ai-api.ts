/**
 * Live FastAPI client adapter for Nexora AI V1 (`AI02` conversational foundation).
 *
 * Zero hardcoded fallback responses: network or HTTP failures throw `AIApiError`.
 */

import { getApiBaseUrl } from "@/lib/api";
import type {
  AIStatusResponse,
  ChatResponse,
  ConversationDetailResponse,
  ConversationListResponse,
  CoordinatorMode,
  DeleteConversationResponse,
  DocumentDetailResponse,
  DocumentListResponse,
  IngestCorpusResponse,
  SuggestedQuestion,
} from "@/types/ai";

export const SUGGESTED_QUESTIONS: SuggestedQuestion[] = [
  {
    module: "ProfitPilot",
    route: "/profitpilot",
    prompt: "What were October 2026 revenue, operating expenses, and net profit?",
  },
  {
    module: "SupplyIQ",
    route: "/supplyiq",
    prompt: "Which products are low on stock or have incomplete cost records?",
  },
  {
    module: "NeuroBiz",
    route: "/neurobiz",
    prompt: "Give me an executive summary and top products for the full dataset.",
  },
  {
    module: "Nexora Pulse",
    route: "/pulse",
    prompt: "Compare seasonal naive vs Statsmodels ETS forecasts for revenue.",
  },
  {
    module: "Documents",
    route: "/nexora-ai",
    prompt: "What are the supplier payment terms?",
  },
];

export class AIApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "AIApiError";
    this.status = status;
    this.code = code;
  }
}

async function fetchAIJson<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options?.body ? { "Content-Type": "application/json" } : {}),
      ...options?.headers,
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `Nexora AI API responded with HTTP ${response.status}.`;
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // Keep default HTTP error message.
    }
    throw new AIApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

export function fetchAIStatus(signal?: AbortSignal): Promise<AIStatusResponse> {
  return fetchAIJson<AIStatusResponse>("/ai/status", { signal });
}

export function listConversations(
  page = 1,
  pageSize = 30,
  signal?: AbortSignal
): Promise<ConversationListResponse> {
  const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) }).toString();
  return fetchAIJson<ConversationListResponse>(`/ai/conversations?${q}`, { signal });
}

export function createConversation(
  title?: string
): Promise<ConversationDetailResponse> {
  return fetchAIJson<ConversationDetailResponse>("/ai/conversations", {
    method: "POST",
    body: JSON.stringify(title ? { title } : {}),
  });
}

export function getConversation(
  conversationId: string,
  signal?: AbortSignal
): Promise<ConversationDetailResponse> {
  return fetchAIJson<ConversationDetailResponse>(
    `/ai/conversations/${encodeURIComponent(conversationId)}`,
    { signal }
  );
}

export function deleteConversation(
  conversationId: string
): Promise<DeleteConversationResponse> {
  return fetchAIJson<DeleteConversationResponse>(
    `/ai/conversations/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" }
  );
}

export function sendChatMessage(params: {
  conversationId: string | null;
  message: string;
  coordinatorMode?: CoordinatorMode;
}): Promise<ChatResponse> {
  const cleaned = params.message.trim();
  if (!cleaned) {
    return Promise.reject(
      new AIApiError(422, "VALIDATION_ERROR", "Message cannot be empty or whitespace only.")
    );
  }
  return fetchAIJson<ChatResponse>("/ai/chat", {
    method: "POST",
    body: JSON.stringify({
      conversation_id: params.conversationId,
      message: cleaned,
      coordinator_mode: params.coordinatorMode ?? "coordinated",
    }),
  });
}

export function listDocuments(
  docType?: string,
  signal?: AbortSignal
): Promise<DocumentListResponse> {
  const qs = docType ? `?doc_type=${encodeURIComponent(docType)}` : "";
  return fetchAIJson<DocumentListResponse>(`/documents${qs}`, { signal });
}

export function getDocumentDetail(
  identifier: string,
  signal?: AbortSignal
): Promise<DocumentDetailResponse> {
  return fetchAIJson<DocumentDetailResponse>(
    `/documents/${encodeURIComponent(identifier)}`,
    { signal }
  );
}

export function ingestDocuments(force = false): Promise<IngestCorpusResponse> {
  return fetchAIJson<IngestCorpusResponse>("/documents/ingest", {
    method: "POST",
    body: JSON.stringify({ force }),
  });
}
