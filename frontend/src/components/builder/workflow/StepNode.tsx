import React, { memo } from "react";
import { Handle, Position } from "@xyflow/react";
import type { NodeProps } from "@xyflow/react";
import {
  Zap,
  BookOpen,
  GitBranch,
  Wrench,
  Sparkles,
  MessageSquare,
} from "lucide-react";
import type { StepNodeData } from "./WorkflowTemplates";

const NODE_THEMES: Record<
  string,
  {
    border: string;
    activeBorder: string;
    iconBg: string;
    iconColor: string;
    icon: React.ElementType;
    categoryColor: string;
  }
> = {
  trigger: {
    border: "border-slate-200",
    activeBorder: "border-emerald-400 ring-2 ring-emerald-100",
    iconBg: "bg-emerald-50",
    iconColor: "text-emerald-600",
    icon: Zap,
    categoryColor: "text-emerald-600",
  },
  knowledge: {
    border: "border-slate-200",
    activeBorder: "border-sky-400 ring-2 ring-sky-100",
    iconBg: "bg-sky-50",
    iconColor: "text-sky-600",
    icon: BookOpen,
    categoryColor: "text-sky-600",
  },
  condition: {
    border: "border-slate-200",
    activeBorder: "border-amber-400 ring-2 ring-amber-100",
    iconBg: "bg-amber-50",
    iconColor: "text-amber-600",
    icon: GitBranch,
    categoryColor: "text-amber-600",
  },
  action: {
    border: "border-slate-200",
    activeBorder: "border-purple-400 ring-2 ring-purple-100",
    iconBg: "bg-purple-50",
    iconColor: "text-purple-600",
    icon: Wrench,
    categoryColor: "text-purple-600",
  },
  ai_response: {
    border: "border-slate-200",
    activeBorder: "border-indigo-400 ring-2 ring-indigo-100",
    iconBg: "bg-indigo-50",
    iconColor: "text-indigo-600",
    icon: Sparkles,
    categoryColor: "text-indigo-600",
  },
  reply: {
    border: "border-slate-200",
    activeBorder: "border-teal-400 ring-2 ring-teal-100",
    iconBg: "bg-teal-50",
    iconColor: "text-teal-600",
    icon: MessageSquare,
    categoryColor: "text-teal-600",
  },
};

export const StepNode = memo(({ data, selected }: NodeProps) => {
  const nodeData = data as unknown as StepNodeData;
  const theme = NODE_THEMES[nodeData.type] || NODE_THEMES.ai_response;
  const IconComponent = theme.icon;

  const isTrigger = nodeData.type === "trigger";
  const isCondition = nodeData.type === "condition";
  const isReply = nodeData.type === "reply";

  return (
    <div
      className={`relative w-56 bg-white rounded-xl border-2 shadow-sm transition-all duration-150 ${
        selected
          ? theme.activeBorder + " shadow-md"
          : theme.border + " hover:border-slate-300 hover:shadow"
      }`}
    >
      {/* Top colour accent strip */}
      <div
        className={`h-0.5 rounded-t-xl ${
          nodeData.type === "trigger"
            ? "bg-emerald-400"
            : nodeData.type === "knowledge"
            ? "bg-sky-400"
            : nodeData.type === "condition"
            ? "bg-amber-400"
            : nodeData.type === "action"
            ? "bg-purple-400"
            : nodeData.type === "ai_response"
            ? "bg-indigo-400"
            : "bg-teal-400"
        }`}
      />

      {/* Input Handle */}
      {!isTrigger && (
        <Handle
          type="target"
          position={Position.Left}
          className="!w-3 !h-3 !-left-1.5 !bg-white !border-2 !border-slate-400 hover:!border-sky-500 transition"
        />
      )}

      {/* Card Body */}
      <div className="p-3 flex items-start gap-2.5">
        <div
          className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${theme.iconBg}`}
        >
          <IconComponent className={`w-4.5 h-4.5 ${theme.iconColor}`} />
        </div>
        <div className="flex-1 min-w-0">
          <span
            className={`block text-[9px] font-bold uppercase tracking-wider mb-0.5 ${theme.categoryColor}`}
          >
            {nodeData.category}
          </span>
          <h4 className="text-xs font-semibold text-slate-900 truncate leading-tight">
            {nodeData.title}
          </h4>
          {nodeData.summary && (
            <p
              className="text-[10px] text-slate-500 truncate mt-0.5 leading-tight"
              title={nodeData.summary}
            >
              {nodeData.summary}
            </p>
          )}
        </div>
      </div>

      {/* Output Handle — regular nodes */}
      {!isCondition && !isReply && (
        <Handle
          type="source"
          position={Position.Right}
          className="!w-3 !h-3 !-right-1.5 !bg-white !border-2 !border-slate-400 hover:!border-sky-500 transition"
        />
      )}

      {/* Condition: Yes (green) + No (orange) handles */}
      {isCondition && (
        <>
          {/* YES handle */}
          <Handle
            id="yes"
            type="source"
            position={Position.Right}
            style={{ top: "33%", background: "#10b981", border: "2px solid white" }}
            className="!w-3.5 !h-3.5 !-right-1.5"
          />
          <div
            className="absolute -right-8 text-[9px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-1 py-0.5 rounded pointer-events-none"
            style={{ top: "calc(33% - 8px)" }}
          >
            Yes
          </div>

          {/* NO handle */}
          <Handle
            id="no"
            type="source"
            position={Position.Right}
            style={{ top: "66%", background: "#f97316", border: "2px solid white" }}
            className="!w-3.5 !h-3.5 !-right-1.5"
          />
          <div
            className="absolute -right-7 text-[9px] font-bold text-orange-700 bg-orange-50 border border-orange-200 px-1 py-0.5 rounded pointer-events-none"
            style={{ top: "calc(66% - 8px)" }}
          >
            No
          </div>
        </>
      )}
    </div>
  );
});

StepNode.displayName = "StepNode";
