import type { Node, Edge } from "@xyflow/react";

export interface StepNodeData {
  type: "trigger" | "knowledge" | "condition" | "action" | "ai_response" | "reply";
  category: string;
  title: string;
  summary?: string;
  config: Record<string, any>;
  [key: string]: any;
}

export interface WorkflowTemplate {
  id: string;
  name: string;
  description: string;
  nodes: Node<StepNodeData>[];
  edges: Edge[];
}

export const WORKFLOW_TEMPLATES: Record<string, WorkflowTemplate> = {
  knowledge_assistant: {
    id: "knowledge_assistant",
    name: "Knowledge assistant",
    description: "Searches knowledge base for context and synthesizes an AI response.",
    nodes: [
      {
        id: "n_trigger",
        type: "stepNode",
        position: { x: 80, y: 150 },
        data: {
          type: "trigger",
          category: "Trigger",
          title: "Message received",
          summary: "Runs on every incoming user message",
          config: { event: "chat_message" },
        },
      },
      {
        id: "n_knowledge",
        type: "stepNode",
        position: { x: 360, y: 150 },
        data: {
          type: "knowledge",
          category: "Knowledge",
          title: "Search knowledge",
          summary: "Vector similarity search across documents",
          config: { query: "{{message}}", top_k: 5 },
        },
      },
      {
        id: "n_ai",
        type: "stepNode",
        position: { x: 640, y: 150 },
        data: {
          type: "ai_response",
          category: "AI agent",
          title: "Generate response",
          summary: "Grounds output in retrieved knowledge snippets",
          config: {
            provider: "gemini",
            tier: "fast",
            temperature: 0.2,
            use_knowledge: true,
            instructions: "Answer concisely using knowledge base results. If not found in knowledge, politely clarify.",
          },
        },
      },
      {
        id: "n_reply",
        type: "stepNode",
        position: { x: 920, y: 150 },
        data: {
          type: "reply",
          category: "Conversation",
          title: "Send reply",
          summary: "Delivers response to user in chat",
          config: { text: "{{ai.response}}" },
        },
      },
    ],
    edges: [
      { id: "e_trig_know", source: "n_trigger", target: "n_knowledge", animated: false },
      { id: "e_know_ai", source: "n_knowledge", target: "n_ai", animated: false },
      { id: "e_ai_reply", source: "n_ai", target: "n_reply", animated: false },
    ],
  },

  ticket_router: {
    id: "ticket_router",
    name: "Ticket router",
    description: "Routes helpdesk issues to ticket creation action, otherwise sends a polite reply.",
    nodes: [
      {
        id: "n_trig",
        type: "stepNode",
        position: { x: 80, y: 180 },
        data: {
          type: "trigger",
          category: "Trigger",
          title: "Message received",
          summary: "Runs on every incoming user message",
          config: { event: "chat_message" },
        },
      },
      {
        id: "n_cond",
        type: "stepNode",
        position: { x: 360, y: 180 },
        data: {
          type: "condition",
          category: "Logic",
          title: "Check Helpdesk Query",
          summary: "if {{message}} contains 'helpdesk'",
          config: { check: "message", rule: "contains", value: "helpdesk" },
        },
      },
      {
        id: "n_action",
        type: "stepNode",
        position: { x: 660, y: 80 },
        data: {
          type: "action",
          category: "Action",
          title: "Create support ticket",
          summary: "create_ticket({{message}})",
          config: {
            action: "create_ticket",
            args: { title: "Helpdesk Request", description: "{{message}}" },
          },
        },
      },
      {
        id: "n_ticket_reply",
        type: "stepNode",
        position: { x: 950, y: 80 },
        data: {
          type: "reply",
          category: "Conversation",
          title: "Confirm Ticket",
          summary: "Delivers created ticket confirmation",
          config: {
            text: "I have created support ticket #{{ticket.id}} for you. Our team will review your request promptly.",
          },
        },
      },
      {
        id: "n_default_reply",
        type: "stepNode",
        position: { x: 660, y: 300 },
        data: {
          type: "reply",
          category: "Conversation",
          title: "General Reply",
          summary: "Standard conversational greeting",
          config: {
            text: "Hello! How can I assist you with your questions today?",
          },
        },
      },
    ],
    edges: [
      { id: "e_trig_cond", source: "n_trig", target: "n_cond", animated: false },
      { id: "e_cond_yes", source: "n_cond", sourceHandle: "yes", target: "n_action", animated: false, label: "Yes" },
      { id: "e_act_rep", source: "n_action", target: "n_ticket_reply", animated: false },
      { id: "e_cond_no", source: "n_cond", sourceHandle: "no", target: "n_default_reply", animated: false, label: "No" },
    ],
  },

  sales_lead_pipeline: {
    id: "sales_lead_pipeline",
    name: "Sales W1: Lead Pipeline",
    description: "Dedupe lead -> company_research -> score_lead -> draft_outreach -> CRM & follow-up task.",
    nodes: [
      {
        id: "w1_trig",
        type: "stepNode",
        position: { x: 60, y: 180 },
        data: { type: "trigger", category: "Trigger", title: "New lead received", summary: "Domain or lead details", config: { event: "chat_message" } },
      },
      {
        id: "w1_find",
        type: "stepNode",
        position: { x: 320, y: 180 },
        data: { type: "action", category: "Action", title: "Find lead (dedupe)", summary: "find_lead({{message}})", config: { action: "find_lead", args: { domain: "{{message}}" } } },
      },
      {
        id: "w1_research",
        type: "stepNode",
        position: { x: 580, y: 180 },
        data: { type: "action", category: "Action", title: "Company research", summary: "company_research({{message}})", config: { action: "company_research", args: { domain: "{{message}}" } } },
      },
      {
        id: "w1_score",
        type: "stepNode",
        position: { x: 840, y: 180 },
        data: { type: "action", category: "Action", title: "Score lead (ICP/BANT)", summary: "score_lead(profile)", config: { action: "score_lead", args: {} } },
      },
      {
        id: "w1_reply",
        type: "stepNode",
        position: { x: 1100, y: 180 },
        data: { type: "reply", category: "Conversation", title: "Return brief & draft", summary: "Sourced brief + approval draft", config: { text: "{{ai.response}}" } },
      },
    ],
    edges: [
      { id: "w1_e1", source: "w1_trig", target: "w1_find" },
      { id: "w1_e2", source: "w1_find", target: "w1_research" },
      { id: "w1_e3", source: "w1_research", target: "w1_score" },
      { id: "w1_e4", source: "w1_score", target: "w1_reply" },
    ],
  },

  sales_kpi_report: {
    id: "sales_kpi_report",
    name: "Sales W2: KPI Report",
    description: "Computes pandas KPIs and narrates changes, risks, and top 3 actions.",
    nodes: [
      {
        id: "w2_trig",
        type: "stepNode",
        position: { x: 80, y: 160 },
        data: { type: "trigger", category: "Trigger", title: "KPI request / schedule", summary: "On demand or Monday 09:00", config: { event: "chat_message" } },
      },
      {
        id: "w2_kpi",
        type: "stepNode",
        position: { x: 350, y: 160 },
        data: { type: "action", category: "Action", title: "Compute KPIs (pandas)", summary: "kpi_report(current)", config: { action: "kpi_report", args: { period: "current" } } },
      },
      {
        id: "w2_ai",
        type: "stepNode",
        position: { x: 620, y: 160 },
        data: { type: "ai_response", category: "AI agent", title: "Narrate KPI summary", summary: "What changed, risks, top 3 actions", config: { tier: "fast", temperature: 0.1, instructions: "Summarize the exact computed KPI numbers. Never invent numbers. List what changed, risks, and top 3 actions." } },
      },
      {
        id: "w2_reply",
        type: "stepNode",
        position: { x: 890, y: 160 },
        data: { type: "reply", category: "Conversation", title: "Send KPI report", summary: "Delivers weekly KPI summary", config: { text: "{{ai.response}}" } },
      },
    ],
    edges: [
      { id: "w2_e1", source: "w2_trig", target: "w2_kpi" },
      { id: "w2_e2", source: "w2_kpi", target: "w2_ai" },
      { id: "w2_e3", source: "w2_ai", target: "w2_reply" },
    ],
  },

  sales_faq: {
    id: "sales_faq",
    name: "Sales W3: Sales FAQ",
    description: "Escalates pricing/contract negotiation; answers product FAQs with citations.",
    nodes: [
      {
        id: "w3_trig",
        type: "stepNode",
        position: { x: 80, y: 180 },
        data: { type: "trigger", category: "Trigger", title: "Message received", summary: "Incoming sales FAQ", config: { event: "chat_message" } },
      },
      {
        id: "w3_cond",
        type: "stepNode",
        position: { x: 350, y: 180 },
        data: { type: "condition", category: "Logic", title: "Pricing or contract?", summary: "if {{message}} contains 'contract'", config: { check: "message", rule: "contains", value: "contract" } },
      },
      {
        id: "w3_escalate",
        type: "stepNode",
        position: { x: 640, y: 80 },
        data: { type: "reply", category: "Conversation", title: "Escalate to manager", summary: "Human-only pricing/contract", config: { text: "Pricing negotiations and contract terms require confirmation with our sales manager. I have flagged this for human follow-up." } },
      },
      {
        id: "w3_know",
        type: "stepNode",
        position: { x: 640, y: 270 },
        data: { type: "knowledge", category: "Knowledge", title: "Search sales docs", summary: "Vector search with citations", config: { query: "{{message}}", top_k: 5 } },
      },
      {
        id: "w3_ai",
        type: "stepNode",
        position: { x: 910, y: 270 },
        data: { type: "ai_response", category: "AI agent", title: "Answer with citations", summary: "Grounded in sales docs", config: { tier: "fast", temperature: 0.1, instructions: "Answer only from knowledge results with citations. Say unknown if not found." } },
      },
      {
        id: "w3_reply",
        type: "stepNode",
        position: { x: 1180, y: 270 },
        data: { type: "reply", category: "Conversation", title: "Send FAQ reply", summary: "Delivers cited answer", config: { text: "{{ai.response}}" } },
      },
    ],
    edges: [
      { id: "w3_e1", source: "w3_trig", target: "w3_cond" },
      { id: "w3_e_yes", source: "w3_cond", sourceHandle: "yes", target: "w3_escalate", label: "Yes" },
      { id: "w3_e_no", source: "w3_cond", sourceHandle: "no", target: "w3_know", label: "No" },
      { id: "w3_e3", source: "w3_know", target: "w3_ai" },
      { id: "w3_e4", source: "w3_ai", target: "w3_reply" },
    ],
  },
};
