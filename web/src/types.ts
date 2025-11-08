export type MessageRole = "user" | "assistant";

export interface ChatMessage {
  type: MessageRole;
  content: string;
  intent?: string | null;
}

export interface StreamUpdate {
  trace?: string[];
  intent?: string | null;
  metadata?: Record<string, unknown> | null;
  policy_results?: unknown;
  process_results?: unknown;
  hr_results?: unknown;
  agent_response?: string | null;
  final_answer?: string | null;
}

