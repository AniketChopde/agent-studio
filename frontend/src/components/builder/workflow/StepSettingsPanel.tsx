import React, { useRef } from "react";
import type { Node } from "@xyflow/react";
import {
  X,
  Trash2,
  Sparkles,
  Zap,
  BookOpen,
  GitBranch,
  Wrench,
  MessageSquare,
  Info,
  Layers,
} from "lucide-react";
import type { StepNodeData } from "./WorkflowTemplates";

interface StepSettingsPanelProps {
  selectedNode: Node<StepNodeData> | null;
  onUpdateNode: (nodeId: string, updatedData: Partial<StepNodeData>) => void;
  onDeleteNode: (nodeId: string) => void;
  onClose: () => void;
  availableTools?: string[];
}

export const StepSettingsPanel: React.FC<StepSettingsPanelProps> = ({
  selectedNode,
  onUpdateNode,
  onDeleteNode,
  onClose,
  availableTools = ["create_ticket", "check_ticket_status"],
}) => {
  const instructionsRef = useRef<HTMLTextAreaElement>(null);
  const replyTextRef = useRef<HTMLTextAreaElement>(null);

  if (!selectedNode) {
    return (
      <div className="w-64 border-l border-slate-200 bg-slate-50/70 flex flex-col h-full p-5 text-slate-500 overflow-y-auto shrink-0">
        <div className="my-auto text-center">
          <div className="w-10 h-10 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center justify-center mx-auto mb-3 text-slate-400">
            <Layers className="w-5 h-5" />
          </div>
          <h3 className="text-xs font-semibold text-slate-800">
            Every step has a purpose
          </h3>
          <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">
            Click any block on the canvas to configure its rules, prompts, knowledge base, tools, and variables.
          </p>
        </div>
      </div>
    );
  }

  const { data, id } = selectedNode;
  const isTrigger = data.type === "trigger";
  const config = data.config || {};

  const handleConfigChange = (key: string, val: any) => {
    const newConfig = { ...config, [key]: val };
    let summary = data.summary;
    if (data.type === "condition") {
      summary = `if {{${newConfig.check || "message"}}} ${newConfig.rule || "contains"} '${newConfig.value || ""}'`;
    } else if (data.type === "knowledge") {
      summary = `Query: ${newConfig.query || "{{message}}"} (top ${newConfig.top_k || 5})`;
    } else if (data.type === "action") {
      summary = `${newConfig.action || "create_ticket"}(...)`;
    } else if (data.type === "reply") {
      summary = newConfig.text?.slice(0, 32) || "{{ai.response}}";
    }

    onUpdateNode(id, {
      config: newConfig,
      summary,
    });
  };

  const insertVariableIntoField = (varName: string, fieldKey: "instructions" | "text") => {
    const targetRef = fieldKey === "instructions" ? instructionsRef.current : replyTextRef.current;
    const currentVal = config[fieldKey] || "";
    const token = `{{${varName}}}`;

    if (targetRef) {
      const start = targetRef.selectionStart || currentVal.length;
      const end = targetRef.selectionEnd || currentVal.length;
      const newVal = currentVal.substring(0, start) + token + currentVal.substring(end);
      handleConfigChange(fieldKey, newVal);
      setTimeout(() => {
        targetRef.focus();
        targetRef.setSelectionRange(start + token.length, start + token.length);
      }, 50);
    } else {
      handleConfigChange(fieldKey, currentVal ? `${currentVal} ${token}` : token);
    }
  };

  return (
    <div className="w-80 border-l border-slate-200 bg-white flex flex-col h-full shadow-sm shrink-0">
      {/* Panel Header */}
      <div className="p-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-md bg-white border border-slate-200 flex items-center justify-center text-slate-700">
            {data.type === "trigger" && <Zap className="w-4 h-4 text-emerald-600" />}
            {data.type === "knowledge" && <BookOpen className="w-4 h-4 text-sky-600" />}
            {data.type === "condition" && <GitBranch className="w-4 h-4 text-amber-600" />}
            {data.type === "action" && <Wrench className="w-4 h-4 text-purple-600" />}
            {data.type === "ai_response" && <Sparkles className="w-4 h-4 text-indigo-600" />}
            {data.type === "reply" && <MessageSquare className="w-4 h-4 text-teal-600" />}
          </div>
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
              {data.category}
            </span>
            <h3 className="text-xs font-semibold text-slate-900 leading-tight">
              {data.title}
            </h3>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-1 rounded text-slate-400 hover:text-slate-600 hover:bg-slate-200 transition"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Panel Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        {/* Step Name */}
        <div>
          <label className="block text-[11px] font-medium text-slate-700 mb-1">
            Step Name
          </label>
          <input
            type="text"
            value={data.title}
            onChange={(e) => onUpdateNode(id, { title: e.target.value })}
            className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 focus:outline-hidden"
          />
        </div>

        {/* Node Specific Controls */}
        {data.type === "trigger" && (
          <div className="space-y-3">
            <div className="p-3 bg-emerald-50 border border-emerald-100 rounded-lg text-emerald-900 space-y-1">
              <div className="flex items-center gap-1.5 font-medium text-[11px]">
                <Info className="w-3.5 h-3.5 text-emerald-600" />
                Root Trigger
              </div>
              <p className="text-[11px] text-emerald-700 leading-relaxed">
                This step automatically triggers whenever a customer sends a new message in chat.
              </p>
            </div>
            <div>
              <span className="text-[11px] font-medium text-slate-600 block mb-1">
                Provided State Variables:
              </span>
              <div className="space-y-1">
                <div className="p-1.5 rounded bg-slate-50 border border-slate-200 text-slate-700 font-mono text-[10px]">
                  {"{{message}}"} <span className="text-slate-400 font-sans">- User's incoming message</span>
                </div>
                <div className="p-1.5 rounded bg-slate-50 border border-slate-200 text-slate-700 font-mono text-[10px]">
                  {"{{system.agent_id}}"} <span className="text-slate-400 font-sans">- Active agent identifier</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {data.type === "condition" && (
          <div className="space-y-3">
            <div className="p-2.5 bg-amber-50 border border-amber-200 rounded-lg text-amber-900 text-[11px] space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-[11px]">
                <GitBranch className="w-3.5 h-3.5 text-amber-600" />
                Branching Logic
              </div>
              <p className="text-amber-800">
                Connect both <strong>Yes</strong> (green) and <strong>No</strong> (orange) handles to define both paths.
              </p>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Check Variable
              </label>
              <select
                value={config.check || "message"}
                onChange={(e) => handleConfigChange("check", e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 bg-white"
              >
                <option value="message">Customer message ({"{{message}}"})</option>
                <option value="knowledge.has_matches">Knowledge has matches ({"{{knowledge.has_matches}}"})</option>
                <option value="ticket.status">Ticket status ({"{{ticket.status}}"})</option>
                <option value="ticket.id">Ticket ID ({"{{ticket.id}}"})</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Rule
              </label>
              <select
                value={config.rule || "contains"}
                onChange={(e) => handleConfigChange("rule", e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 bg-white"
              >
                <option value="contains">Contains</option>
                <option value="does_not_contain">Does not contain</option>
                <option value="equals">Equals</option>
                <option value="is_empty">Is empty</option>
                <option value="is_not_empty">Is not empty</option>
              </select>
            </div>

            {config.rule !== "is_empty" && config.rule !== "is_not_empty" && (
              <div>
                <label className="block text-[11px] font-medium text-slate-700 mb-1">
                  Compare with
                </label>
                <input
                  type="text"
                  value={config.value || ""}
                  placeholder="e.g. helpdesk, refund, support"
                  onChange={(e) => handleConfigChange("value", e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 focus:outline-hidden"
                />
              </div>
            )}
          </div>
        )}

        {data.type === "knowledge" && (
          <div className="space-y-3">
            <div className="p-2.5 bg-sky-50 border border-sky-100 rounded-lg text-sky-900 text-[11px]">
              Searches indexed documents in the <strong>Knowledge (RAG)</strong> tab via vector similarity.
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Search Query Template
              </label>
              <input
                type="text"
                value={config.query || "{{message}}"}
                onChange={(e) => handleConfigChange("query", e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs font-mono focus:ring-1 focus:ring-sky-500"
              />
              <p className="text-[10px] text-slate-400 mt-1">
                Defaults to incoming user query: {"{{message}}"}
              </p>
            </div>

            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-[11px] font-medium text-slate-700">
                  Top Results (top_k)
                </label>
                <span className="text-[11px] font-bold text-sky-600">{config.top_k || 5}</span>
              </div>
              <input
                type="range"
                min={1}
                max={10}
                value={config.top_k || 5}
                onChange={(e) => handleConfigChange("top_k", parseInt(e.target.value))}
                className="w-full accent-sky-600"
              />
            </div>

            <div>
              <span className="text-[11px] font-medium text-slate-600 block mb-1">
                Output Variables:
              </span>
              <div className="p-2 rounded bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700">
                <div>{"{{knowledge.results}}"} - Retrieved text snippets</div>
                <div>{"{{knowledge.has_matches}}"} - Boolean (true/false)</div>
              </div>
            </div>
          </div>
        )}

        {data.type === "action" && (
          <div className="space-y-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Action / Tool
              </label>
              <select
                value={config.action || "create_ticket"}
                onChange={(e) => handleConfigChange("action", e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 bg-white"
              >
                <option value="create_ticket">Create support ticket (create_ticket)</option>
                <option value="check_ticket_status">Check ticket status (check_ticket_status)</option>
                {availableTools
                  .filter((t) => t !== "create_ticket" && t !== "check_ticket_status")
                  .map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
              </select>
              <p className="text-[10px] text-slate-400 mt-1">
                Additional tools can be enabled in the Tools & Connectors tab.
              </p>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Ticket Title / Argument
              </label>
              <input
                type="text"
                value={config.args?.title || "Helpdesk Request"}
                onChange={(e) =>
                  handleConfigChange("args", { ...config.args, title: e.target.value })
                }
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Issue Description
              </label>
              <input
                type="text"
                value={config.args?.description || "{{message}}"}
                onChange={(e) =>
                  handleConfigChange("args", { ...config.args, description: e.target.value })
                }
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs font-mono focus:ring-1 focus:ring-sky-500"
              />
            </div>

            <div>
              <span className="text-[11px] font-medium text-slate-600 block mb-1">
                Output Variables:
              </span>
              <div className="p-2 rounded bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700 space-y-0.5">
                <div>{"{{ticket.id}}"} - Generated ticket code</div>
                <div>{"{{ticket.status}}"} - Status (Open/Resolved)</div>
              </div>
            </div>
          </div>
        )}

        {data.type === "ai_response" && (
          <div className="space-y-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Model Tier / LLM
              </label>
              <select
                value={config.tier || "fast"}
                onChange={(e) => handleConfigChange("tier", e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-sky-500 bg-white"
              >
                <option value="fast">Google Gemini (Fast - 3.1 Flash Lite)</option>
                <option value="pro">Google Gemini (Advanced - 3.8 Pro)</option>
              </select>
            </div>

            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="text-[11px] font-medium text-slate-700">
                  Temperature
                </label>
                <span className="text-[11px] font-bold text-indigo-600">
                  {config.temperature ?? 0.2}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.1}
                value={config.temperature ?? 0.2}
                onChange={(e) => handleConfigChange("temperature", parseFloat(e.target.value))}
                className="w-full accent-indigo-600"
              />
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Reasoning Instructions
              </label>
              <textarea
                ref={instructionsRef}
                rows={4}
                value={config.instructions || ""}
                onChange={(e) => handleConfigChange("instructions", e.target.value)}
                placeholder="e.g. Answer concisely using knowledge base results. Cite sources."
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs focus:ring-1 focus:ring-indigo-500 focus:outline-hidden"
              />

              {/* Insert variable chips */}
              <div className="mt-1.5">
                <span className="text-[10px] font-semibold text-slate-500 block mb-1">
                  Insert a variable:
                </span>
                <div className="flex flex-wrap gap-1">
                  {[
                    { label: "Customer message", varName: "message" },
                    { label: "Knowledge results", varName: "knowledge.results" },
                    { label: "Ticket ID", varName: "ticket.id" },
                    { label: "Ticket status", varName: "ticket.status" },
                  ].map((chip) => (
                    <button
                      key={chip.varName}
                      type="button"
                      onClick={() => insertVariableIntoField(chip.varName, "instructions")}
                      className="px-2 py-0.5 rounded-md bg-indigo-50 border border-indigo-200 text-indigo-700 text-[10px] hover:bg-indigo-100 transition"
                    >
                      + {chip.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div>
              <span className="text-[11px] font-medium text-slate-600 block mb-1">
                Output Variable:
              </span>
              <div className="p-2 rounded bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700">
                {"{{ai.response}}"} - Generated assistant answer
              </div>
            </div>
          </div>
        )}

        {data.type === "reply" && (
          <div className="space-y-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-700 mb-1">
                Message Text
              </label>
              <textarea
                ref={replyTextRef}
                rows={4}
                value={config.text || ""}
                onChange={(e) => handleConfigChange("text", e.target.value)}
                placeholder="e.g. {{ai.response}} or Your ticket #{{ticket.id}} is created."
                className="w-full px-2.5 py-1.5 rounded-md border border-slate-200 text-xs font-mono focus:ring-1 focus:ring-teal-500 focus:outline-hidden"
              />

              {/* Insert variable chips */}
              <div className="mt-1.5">
                <span className="text-[10px] font-semibold text-slate-500 block mb-1">
                  Insert a variable:
                </span>
                <div className="flex flex-wrap gap-1">
                  {[
                    { label: "AI response", varName: "ai.response" },
                    { label: "Customer message", varName: "message" },
                    { label: "Ticket ID", varName: "ticket.id" },
                    { label: "Ticket status", varName: "ticket.status" },
                  ].map((chip) => (
                    <button
                      key={chip.varName}
                      type="button"
                      onClick={() => insertVariableIntoField(chip.varName, "text")}
                      className="px-2 py-0.5 rounded-md bg-teal-50 border border-teal-200 text-teal-700 text-[10px] hover:bg-teal-100 transition"
                    >
                      + {chip.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="p-2.5 bg-teal-50 border border-teal-100 rounded-lg text-teal-800 text-[11px]">
              This step renders the final response delivered to the customer in chat.
            </div>
          </div>
        )}
      </div>

      {/* Panel Footer */}
      <div className="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
        {!isTrigger ? (
          <button
            onClick={() => onDeleteNode(id)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-rose-600 hover:bg-rose-50 border border-rose-200 rounded-md transition font-medium"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Remove step
          </button>
        ) : (
          <span className="text-[11px] text-slate-400 italic">Trigger step cannot be deleted</span>
        )}
      </div>
    </div>
  );
};
