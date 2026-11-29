export interface ModelCfg {
  provider: "gemini" | "azure_openai";
  tier: "fast" | "pro";
  temperature: number;
}

export interface KnowledgeCfg {
  enabled: boolean;
  top_k: number;
}

export interface LimitsCfg {
  max_steps: number;
  timeout_s: number;
  max_output_chars: number;
}

export interface AgentConfig {
  name: string;
  slug: string;
  instructions: string;
  welcome_message?: string;
  starters: string[];
  model: ModelCfg;
  knowledge: KnowledgeCfg;
  tools: any[];
  flows: string[];
  sub_agents: any[];
  limits: LimitsCfg;
}

export interface Agent {
  id: string;
  slug: string;
  name: string;
  description?: string;
  draft_config: AgentConfig;
  published_version_id?: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  role: "human" | "ai" | "system";
  content: string;
  run_id?: string;
  latency_ms?: number;
  tokens?: number;
  steps?: any[];
}
