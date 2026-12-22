/** Shared TypeScript contracts for Nexora AI V1 (`AI02` conversational foundation). */

export type CoordinatorMode = "basic_retrieval" | "context_aware" | "coordinated";
export type MessageRole = "user" | "assistant";
export type MessageStatus = "answered" | "needs_clarification" | "abstained" | "error";
export type ModelClass = "local" | "hosted" | "fake";

export interface AIModelInfo {
  provider: string;
  model_id: string;
  model_class: ModelClass;
  degraded: boolean;
  is_development_placeholder: boolean;
  prompt_version: string;
  latency_ms?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
}

export interface EvidenceRef {
  id: string;
  alias: string;
  evidence_type: "calculation" | "record" | "document" | "estimate";
  source_id: string;
  locator: string;
  source_module?: string | null;
  evidence_kind?: string | null;
  period?: Record<string, unknown> | null;
  as_of?: string | null;
  units?: string | null;
  currency?: string | null;
  data_status?: string | null;
  navigation_url?: string | null;
  content_sha256?: string | null;
  definition_version?: string | null;
  dataset_version?: string | null;
  facts?: Record<string, unknown>;
  limitations?: string[];
}

export interface ClaimItem {
  claim_index: number;
  claim_text: string;
  category?: string | null;
  support: "direct" | "computed" | "contradiction" | "no_support";
  verification_status?: string | null;
  evidence_ids: string[];
  numeric_check_passed?: boolean | null;
  reason?: string | null;
  verifier_version?: string;
}

export interface VerificationSummary {
  verifier_version: string;
  overall_status: string;
  answer_status: string;
  checks_run: number;
  checks_passed: number;
  checks_failed: number;
  rejected_claims: string[];
  warnings: string[];
  repair_attempted: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  reference_date: string;
  message_count: number;
  last_message_preview: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationListResponse {
  items: ConversationSummary[];
  page: number;
  page_size: number;
  total: number;
}

export interface MessageResponse {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  status: MessageStatus | null;
  structured_query: Record<string, unknown> | null;
  clarifying_question: string | null;
  clarification_options?: string[];
  context_mode?: string | null;
  execution_trace?: Record<string, unknown> | null;
  abstention_reason: string | null;
  limitations: string[];
  claims: ClaimItem[];
  evidence: EvidenceRef[];
  verification?: VerificationSummary | null;
  model_info: AIModelInfo | null;
  created_at: string;
}

export interface ConversationDetailResponse {
  id: string;
  title: string;
  reference_date: string;
  state: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  messages: MessageResponse[];
}

export interface ChatResponse {
  conversation_id: string;
  conversation_title: string;
  user_message: MessageResponse;
  assistant_message: MessageResponse;
  status: MessageStatus;
  answer: string;
  clarifying_question: string | null;
  clarification_options?: string[];
  context_mode?: string | null;
  execution_trace?: Record<string, unknown> | null;
  abstention_reason: string | null;
  components_invoked: string[];
  claims: ClaimItem[];
  evidence: EvidenceRef[];
  verification?: VerificationSummary | null;
  limitations: string[];
  model_info: AIModelInfo;
}

export interface DeleteConversationResponse {
  deleted: boolean;
  conversation_id: string;
}

export interface AIStatusResponse {
  milestone: string;
  mode: string;
  llm_connected: boolean;
  rag_connected: boolean;
  tools_connected: boolean;
  provider: string;
  model_id: string;
  model_class: ModelClass;
  is_development_placeholder: boolean;
  workspace_name: string;
  is_synthetic: boolean;
  reference_date: string;
  prompt_version?: string;
  embedding_model?: string | null;
  embedding_dim?: number | null;
  flags: Record<string, boolean | number>;
  note: string;
}

export interface DocumentSummary {
  id: string;
  doc_code: string;
  title: string;
  doc_type: string;
  version: string;
  effective_date: string | null;
  source_filename: string;
  mime_type: string;
  sha256: string;
  page_count: number;
  chunk_count: number;
  index_status: string;
  error_message: string | null;
  is_synthetic: boolean;
  ingested_at: string;
}

export interface DocumentListResponse {
  items: DocumentSummary[];
  total: number;
  indexed_count: number;
  corpus_version: string;
}

export interface DocumentChunkItem {
  chunk_index: number;
  chunk_ref: string;
  page_number: number | null;
  locator: string;
  content: string;
  token_count: number;
}

export interface DocumentDetailResponse {
  document: DocumentSummary;
  chunks: DocumentChunkItem[];
}

export interface IngestCorpusResponse {
  corpus_version: string;
  embedding_model: string;
  embedding_dim: number;
  total_documents: number;
  indexed_count: number;
  skipped_count: number;
  failed_count: number;
  total_chunks: number;
  latency_ms: number;
}

export interface SuggestedQuestion {
  module: "ProfitPilot" | "SupplyIQ" | "NeuroBiz" | "Nexora Pulse" | "Documents";
  route: string;
  prompt: string;
}
