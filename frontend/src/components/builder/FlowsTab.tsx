import React, { useState, useCallback, useMemo } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  addEdge,
  MarkerType,
  BackgroundVariant,
} from "@xyflow/react";
import type {
  Node,
  Edge,
  Connection,
} from "@xyflow/react";
import {
  Check,
  Save,
  CheckCircle2,
  Sparkles,
  BookOpen,
  GitBranch,
  Wrench,
  MessageSquare,
  ShieldAlert,
  Loader2,
  ChevronDown,
  X,
} from "lucide-react";
import { StepNode } from "./workflow/StepNode";
import { LabeledEdge } from "./workflow/LabeledEdge";
import { StepSettingsPanel } from "./workflow/StepSettingsPanel";
import { WORKFLOW_TEMPLATES } from "./workflow/WorkflowTemplates";
import type { StepNodeData } from "./workflow/WorkflowTemplates";
import { api, API_BASE, getAuthToken } from "../../api/client";

interface FlowsTabProps {
  agentId: string;
  agent?: any;
  config?: any;
  onChangeConfig?: (updatedConfig: any) => void;
  onSave?: () => Promise<void>;
  isDirty?: boolean;
}

const nodeTypes = { stepNode: StepNode };
const edgeTypes = { labeledEdge: LabeledEdge };

const ADD_STEP_CHIPS = [
  {
    type: "knowledge" as StepNodeData["type"],
    label: "Knowledge",
    icon: BookOpen,
    cls: "text-sky-700 bg-sky-50 border-sky-200 hover:bg-sky-100",
    iconCls: "text-sky-500",
  },
  {
    type: "condition" as StepNodeData["type"],
    label: "Condition",
    icon: GitBranch,
    cls: "text-amber-700 bg-amber-50 border-amber-200 hover:bg-amber-100",
    iconCls: "text-amber-500",
  },
  {
    type: "action" as StepNodeData["type"],
    label: "Action",
    icon: Wrench,
    cls: "text-purple-700 bg-purple-50 border-purple-200 hover:bg-purple-100",
    iconCls: "text-purple-500",
  },
  {
    type: "ai_response" as StepNodeData["type"],
    label: "AI response",
    icon: Sparkles,
    cls: "text-indigo-700 bg-indigo-50 border-indigo-200 hover:bg-indigo-100",
    iconCls: "text-indigo-500",
  },
  {
    type: "reply" as StepNodeData["type"],
    label: "Reply",
    icon: MessageSquare,
    cls: "text-teal-700 bg-teal-50 border-teal-200 hover:bg-teal-100",
    iconCls: "text-teal-500",
  },
];

export const FlowsTab: React.FC<FlowsTabProps> = ({
  agentId,
  config,
  onChangeConfig,
  onSave,
}) => {
  const initialWorkflow = config?.workflow;

  const initialNodes: Node<StepNodeData>[] = useMemo(() => {
    if (
      initialWorkflow?.nodes &&
      Array.isArray(initialWorkflow.nodes) &&
      initialWorkflow.nodes.length > 0
    ) {
      return initialWorkflow.nodes.map((n: any) => ({
        id: n.id,
        type: "stepNode",
        position: n.position || { x: 100, y: 100 },
        data: {
          type: n.type,
          category:
            n.category ||
            (n.type === "trigger"
              ? "Trigger"
              : n.type === "knowledge"
              ? "Knowledge"
              : n.type === "condition"
              ? "Logic"
              : n.type === "action"
              ? "Action"
              : n.type === "ai_response"
              ? "AI agent"
              : "Conversation"),
          title: n.name || n.title || "Step",
          summary: n.summary,
          config: n.config || {},
        },
      }));
    }
    return WORKFLOW_TEMPLATES.knowledge_assistant.nodes;
  }, [initialWorkflow]);

  const initialEdges: Edge[] = useMemo(() => {
    if (
      initialWorkflow?.edges &&
      Array.isArray(initialWorkflow.edges) &&
      initialWorkflow.edges.length > 0
    ) {
      return initialWorkflow.edges.map((e: any) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        sourceHandle: e.sourceHandle,
        label:
          e.sourceHandle === "yes"
            ? "Yes"
            : e.sourceHandle === "no"
            ? "No"
            : undefined,
        type: "labeledEdge",
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color:
            e.sourceHandle === "yes"
              ? "#10b981"
              : e.sourceHandle === "no"
              ? "#f97316"
              : "#94a3b8",
        },
      }));
    }
    return WORKFLOW_TEMPLATES.knowledge_assistant.edges.map((e) => ({
      ...e,
      type: "labeledEdge",
      markerEnd: { type: MarkerType.ArrowClosed, color: "#94a3b8" },
    }));
  }, [initialWorkflow]);

  const [nodes, setNodes, onNodesChange] =
    useNodesState<Node<StepNodeData>>(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [enabled, setEnabled] = useState<boolean>(
    initialWorkflow?.enabled !== undefined ? initialWorkflow.enabled : true
  );
  const [selectedTemplate, setSelectedTemplate] =
    useState<string>("knowledge_assistant");
  const [isSaved, setIsSaved] = useState<boolean>(true);
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [isSavingWorkflow, setIsSavingWorkflow] = useState<boolean>(false);
  const [validationErrors, setValidationErrors] = useState<any[] | null>(null);
  const [showValidationModal, setShowValidationModal] =
    useState<boolean>(false);

  const syncToParentConfig = useCallback(
    (
      currentNodes: Node<StepNodeData>[],
      currentEdges: Edge[],
      isEnabled: boolean
    ) => {
      if (!onChangeConfig || !config) return;
      const formattedNodes = currentNodes.map((n) => ({
        id: n.id,
        type: n.data.type,
        name: n.data.title,
        category: n.data.category,
        summary: n.data.summary,
        position: n.position,
        config: n.data.config,
      }));
      const formattedEdges = currentEdges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        sourceHandle: e.sourceHandle || null,
      }));
      onChangeConfig({
        ...config,
        workflow: { enabled: isEnabled, nodes: formattedNodes, edges: formattedEdges },
      });
      setIsSaved(false);
    },
    [config, onChangeConfig]
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      const isYes = connection.sourceHandle === "yes";
      const isNo = connection.sourceHandle === "no";
      const newEdge: Edge = {
        ...connection,
        id: `e_${connection.source}_${connection.sourceHandle || "out"}_${connection.target}`,
        type: "labeledEdge",
        label: isYes ? "Yes" : isNo ? "No" : undefined,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isYes ? "#10b981" : isNo ? "#f97316" : "#94a3b8",
        },
      } as Edge;
      setEdges((eds) => {
        const filtered = eds.filter(
          (e) =>
            !(
              e.source === connection.source &&
              e.sourceHandle === connection.sourceHandle
            )
        );
        const next = addEdge(newEdge, filtered);
        syncToParentConfig(nodes, next, enabled);
        return next;
      });
    },
    [nodes, enabled, setEdges, syncToParentConfig]
  );

  const onNodeClick = useCallback((_: React.MouseEvent, node: Node) => {
    setSelectedNodeId(node.id);
  }, []);

  const onPaneClick = useCallback(() => {
    setSelectedNodeId(null);
  }, []);

  const makeEdge = (
    source: string,
    target: string,
    sourceHandle?: string
  ): Edge => {
    const isYes = sourceHandle === "yes";
    const isNo = sourceHandle === "no";
    return {
      id: `e_${source}_${sourceHandle || "out"}_${target}`,
      source,
      target,
      ...(sourceHandle ? { sourceHandle } : {}),
      type: "labeledEdge",
      label: isYes ? "Yes" : isNo ? "No" : undefined,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: isYes ? "#10b981" : isNo ? "#f97316" : "#94a3b8",
      },
    };
  };

  const handleAddStep = (type: StepNodeData["type"]) => {
    const id = `n_${Date.now().toString(36)}`;

    const defaults: Record<
      string,
      { title: string; category: string; summary: string; config: any }
    > = {
      knowledge: {
        title: "Search knowledge",
        category: "Knowledge",
        summary: "Vector similarity search across documents",
        config: { query: "{{message}}", top_k: 5 },
      },
      condition: {
        title: "Check message",
        category: "Logic",
        summary: "if {{message}} contains 'helpdesk'",
        config: { check: "message", rule: "contains", value: "helpdesk" },
      },
      action: {
        title: "Create support ticket",
        category: "Action",
        summary: "create_ticket({{message}})",
        config: {
          action: "create_ticket",
          args: { title: "Helpdesk Request", description: "{{message}}" },
        },
      },
      ai_response: {
        title: "Generate response",
        category: "AI agent",
        summary: "Grounds output in retrieved knowledge",
        config: {
          tier: "fast",
          temperature: 0.2,
          instructions: "Answer concisely using knowledge base results.",
        },
      },
      reply: {
        title: "Send reply",
        category: "Conversation",
        summary: "Delivers response to user in chat",
        config: { text: "{{ai.response}}" },
      },
    };

    const d = defaults[type] || {
      title: "Step",
      category: "Action",
      summary: "",
      config: {},
    };

    let nextNodes = [...nodes];
    let nextEdges = [...edges];

    // Helper: find an existing node to connect from
    const selected = selectedNodeId
      ? nodes.find((n) => n.id === selectedNodeId)
      : undefined;

    // 1. If a non-reply node is selected, attach or splice after it
    let anchor: Node<StepNodeData> | undefined =
      selected && selected.data.type !== "reply" ? selected : undefined;

    // 2. Otherwise find a non-reply node with a free output handle
    if (!anchor) {
      anchor = [...nodes].reverse().find((n) => {
        if (n.data.type === "reply") return false;
        const outs = edges.filter((e) => e.source === n.id);
        if (n.data.type === "condition") {
          return (
            !outs.some((e) => e.sourceHandle === "yes") ||
            !outs.some((e) => e.sourceHandle === "no")
          );
        }
        return outs.length === 0;
      });
    }

    // 3. Otherwise, if adding a non-reply step and there's a reply node, splice right before the last reply node
    let spliceBeforeEdge: Edge | undefined;
    if (!anchor && type !== "reply") {
      const replyNode = [...nodes]
        .reverse()
        .find((n) => n.data.type === "reply");
      if (replyNode) {
        spliceBeforeEdge = edges.find((e) => e.target === replyNode.id);
        if (spliceBeforeEdge) {
          anchor = nodes.find((n) => n.id === spliceBeforeEdge!.source);
        }
      }
    }

    let posX = 80;
    let posY = 160;

    if (anchor) {
      if (anchor.data.type === "condition") {
        const outs = nextEdges.filter((e) => e.source === anchor!.id);
        const hasYes = outs.some((e) => e.sourceHandle === "yes");
        const hasNo = outs.some((e) => e.sourceHandle === "no");
        const handle = !hasYes ? "yes" : !hasNo ? "no" : "yes";
        posX = anchor.position.x + 280;
        posY = anchor.position.y + (handle === "yes" ? -90 : 90);
        nextEdges.push(makeEdge(anchor.id, id, handle));
      } else {
        const existingOut =
          spliceBeforeEdge || nextEdges.find((e) => e.source === anchor!.id);
        posX = anchor.position.x + 270;
        posY = anchor.position.y;

        if (existingOut && type !== "reply") {
          // Splice new node between anchor and existingOut.target
          const oldTargetId = existingOut.target;
          nextEdges = nextEdges.filter((e) => e.id !== existingOut.id);
          nextEdges.push(makeEdge(anchor.id, id, existingOut.sourceHandle ?? undefined));
          nextEdges.push(makeEdge(id, oldTargetId, type === "condition" ? "yes" : undefined));

          // Shift oldTarget and nodes to its right by +270px to make room
          nextNodes = nextNodes.map((n) =>
            n.position.x >= posX
              ? { ...n, position: { ...n.position, x: n.position.x + 270 } }
              : n
          );
        } else if (!existingOut) {
          nextEdges.push(makeEdge(anchor.id, id));
        }
      }
    } else if (nodes.length > 0) {
      const lastNode = nodes[nodes.length - 1];
      posX = lastNode.position.x + 270;
      posY = lastNode.position.y;
    }

    const newNode: Node<StepNodeData> = {
      id,
      type: "stepNode",
      position: { x: posX, y: posY },
      data: { type, ...d },
    };

    nextNodes = [...nextNodes, newNode];
    setNodes(nextNodes);
    setEdges(nextEdges);
    setSelectedNodeId(id);
    syncToParentConfig(nextNodes, nextEdges, enabled);
  };

  const handleUpdateNode = (nodeId: string, updatedData: Partial<StepNodeData>) => {
    const nextNodes = nodes.map((n) =>
      n.id === nodeId ? { ...n, data: { ...n.data, ...updatedData } } : n
    );
    setNodes(nextNodes);
    syncToParentConfig(nextNodes, edges, enabled);
  };

  const handleDeleteNode = (nodeId: string) => {
    const nextNodes = nodes.filter((n) => n.id !== nodeId);
    const nextEdges = edges.filter(
      (e) => e.source !== nodeId && e.target !== nodeId
    );
    setNodes(nextNodes);
    setEdges(nextEdges);
    if (selectedNodeId === nodeId) setSelectedNodeId(null);
    syncToParentConfig(nextNodes, nextEdges, enabled);
  };

  const handleLoadTemplate = () => {
    const tpl = WORKFLOW_TEMPLATES[selectedTemplate];
    if (!tpl) return;
    if (
      nodes.length > 0 &&
      !window.confirm(
        `Load "${tpl.name}" template? This will replace the current canvas.`
      )
    )
      return;
    const newNodes = tpl.nodes.map((n) => ({ ...n, type: "stepNode" }));
    const newEdges = tpl.edges.map((e) => ({
      ...e,
      type: "labeledEdge",
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color:
          e.sourceHandle === "yes"
            ? "#10b981"
            : e.sourceHandle === "no"
            ? "#f97316"
            : "#94a3b8",
      },
    }));
    setNodes(newNodes);
    setEdges(newEdges);
    setSelectedNodeId(null);
    syncToParentConfig(newNodes, newEdges, enabled);
  };

  const handleValidate = async () => {
    setIsValidating(true);
    try {
      const payload = {
        enabled,
        nodes: nodes.map((n) => ({
          id: n.id,
          type: n.data.type,
          name: n.data.title,
          category: n.data.category,
          position: n.position,
          config: n.data.config,
        })),
        edges: edges.map((e) => ({
          id: e.id,
          source: e.source,
          target: e.target,
          sourceHandle: e.sourceHandle || null,
        })),
      };
      const token = getAuthToken();
      const res = await fetch(`${API_BASE}/agents/${agentId}/flows/validate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        setValidationErrors(await res.json());
        setShowValidationModal(true);
      } else {
        alert("Validation endpoint error");
      }
    } catch (e: any) {
      alert("Validation failed: " + e.message);
    } finally {
      setIsValidating(false);
    }
  };

  const handleSaveWorkflow = async () => {
    setIsSavingWorkflow(true);
    try {
      if (onSave) {
        await onSave();
      } else {
        await api.updateAgent(agentId, {
          draft_config: {
            ...config,
            workflow: {
              enabled,
              nodes: nodes.map((n) => ({
                id: n.id,
                type: n.data.type,
                name: n.data.title,
                category: n.data.category,
                summary: n.data.summary,
                position: n.position,
                config: n.data.config,
              })),
              edges: edges.map((e) => ({
                id: e.id,
                source: e.source,
                target: e.target,
                sourceHandle: e.sourceHandle || null,
              })),
            },
          },
        });
      }
      setIsSaved(true);
    } catch (e: any) {
      alert("Failed to save: " + e.message);
    } finally {
      setIsSavingWorkflow(false);
    }
  };

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedNodeId) || null,
    [nodes, selectedNodeId]
  );

  return (
    <div className="flex flex-col h-full w-full bg-white overflow-hidden">
      {/* ── TOP TOOLBAR ─────────────────────────────────────────────────── */}
      <div className="h-12 border-b border-slate-200 bg-white px-4 flex items-center justify-between shrink-0 gap-3">

        {/* Left: Toggle */}
        <label className="flex items-center gap-2 cursor-pointer select-none">
          <button
            type="button"
            onClick={() => {
              setEnabled(!enabled);
              syncToParentConfig(nodes, edges, !enabled);
            }}
            className={`w-9 h-5 rounded-full relative transition-colors duration-200 focus:outline-none ${
              enabled ? "bg-sky-500" : "bg-slate-300"
            }`}
          >
            <span
              className={`absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform duration-200 ${
                enabled ? "translate-x-4" : "translate-x-0"
              }`}
            />
          </button>
          <span className="text-xs font-medium text-slate-700 whitespace-nowrap">
            Use this workflow for conversations
          </span>
        </label>

        {/* Centre: Template picker */}
        <div className="flex items-center gap-1.5 ml-2">
          <span className="text-xs text-slate-500 hidden sm:block">Template:</span>
          <div className="relative">
            <select
              value={selectedTemplate}
              onChange={(e) => setSelectedTemplate(e.target.value)}
              className="appearance-none pl-2.5 pr-7 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-slate-50 text-slate-700 focus:outline-none focus:ring-1 focus:ring-sky-500 cursor-pointer"
            >
              <option value="knowledge_assistant">Knowledge assistant</option>
              <option value="ticket_router">Ticket router</option>
              <option value="sales_lead_pipeline">Sales W1: Lead Pipeline</option>
              <option value="sales_kpi_report">Sales W2: KPI Report</option>
              <option value="sales_faq">Sales W3: Sales FAQ</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400" />
          </div>
          <button
            onClick={handleLoadTemplate}
            className="px-2.5 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 transition whitespace-nowrap"
          >
            Load template
          </button>
        </div>

        {/* Right: status + action buttons */}
        <div className="flex items-center gap-2 ml-auto">
          {/* Save status chip */}
          <div className={`hidden sm:flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-md whitespace-nowrap ${
            isSaved
              ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
              : "bg-amber-50 text-amber-700 border border-amber-200"
          }`}>
            {isSaved ? (
              <><Check className="w-3.5 h-3.5" /> Saved</>
            ) : (
              <><span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" /> Unsaved changes</>
            )}
          </div>

          <button
            onClick={handleValidate}
            disabled={isValidating}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 hover:border-slate-300 transition disabled:opacity-60 whitespace-nowrap"
          >
            {isValidating
              ? <Loader2 className="w-3.5 h-3.5 animate-spin text-sky-500" />
              : <ShieldAlert className="w-3.5 h-3.5 text-sky-500" />
            }
            Validate
          </button>

          <button
            onClick={handleSaveWorkflow}
            disabled={isSavingWorkflow}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-sky-600 hover:bg-sky-500 text-white transition disabled:opacity-60 shadow-sm whitespace-nowrap"
          >
            {isSavingWorkflow
              ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
              : <Save className="w-3.5 h-3.5" />
            }
            Save workflow
          </button>
        </div>
      </div>

      {/* ── ADD STEP CHIPS BAR ──────────────────────────────────────────── */}
      <div className="h-10 border-b border-slate-100 bg-slate-50 px-4 flex items-center gap-2 shrink-0 overflow-x-auto">
        <span className="text-[10px] font-bold tracking-widest text-slate-400 uppercase whitespace-nowrap mr-1">
          Add step
        </span>
        {ADD_STEP_CHIPS.map(({ type, label, icon: Icon, cls, iconCls }) => (
          <button
            key={type}
            onClick={() => handleAddStep(type)}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-medium transition whitespace-nowrap ${cls}`}
          >
            <Icon className={`w-3.5 h-3.5 ${iconCls}`} />
            {label}
          </button>
        ))}
      </div>

      {/* ── CANVAS + SETTINGS PANEL ──────────────────────────────────────── */}
      <div className="flex-1 flex overflow-hidden">
        {/* Canvas */}
        <div className="flex-1 flex flex-col bg-white overflow-hidden">
          <div className="flex-1 relative bg-white">
            <ReactFlow
              className="light"
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              onNodeClick={onNodeClick}
              onPaneClick={onPaneClick}
              nodeTypes={nodeTypes}
              edgeTypes={edgeTypes}
              fitView
              fitViewOptions={{ padding: 0.2 }}
              minZoom={0.25}
              maxZoom={1.6}
              style={{ backgroundColor: "#ffffff" }}
              proOptions={{ hideAttribution: true }}
            >
              <Background
                variant={BackgroundVariant.Dots}
                bgColor="#ffffff"
                color="#cbd5e1"
                gap={20}
                size={1.5}
              />
              <Controls
                className="!shadow-sm !rounded-lg !border !border-slate-200 !overflow-hidden"
              />
              <MiniMap
                style={{ width: 128, height: 84 }}
                className="!rounded-lg !border !border-slate-200 !shadow-sm !bg-slate-50"
                nodeColor={(n: any) => {
                  const t = n.data?.type;
                  if (t === "trigger") return "#10b981";
                  if (t === "knowledge") return "#0284c7";
                  if (t === "condition") return "#f59e0b";
                  if (t === "action") return "#9333ea";
                  if (t === "ai_response") return "#6366f1";
                  return "#0d9488";
                }}
                maskColor="rgba(241, 245, 249, 0.7)"
              />
            </ReactFlow>
          </div>

          {/* Clean Footer Bar */}
          <div className="h-8 border-t border-slate-200 bg-slate-50 px-4 flex items-center justify-between text-[11px] text-slate-500 shrink-0">
            <span>
              <strong className="text-slate-700">{nodes.length}</strong> steps · drag blocks to arrange · connect the dots to set the order
            </span>
            <span className="text-slate-400">Click a block to edit</span>
          </div>
        </div>

        {/* Step Settings Panel */}
        <StepSettingsPanel
          selectedNode={selectedNode}
          onUpdateNode={handleUpdateNode}
          onDeleteNode={handleDeleteNode}
          onClose={() => setSelectedNodeId(null)}
          availableTools={
            config?.tools?.map((t: any) => t.name) || [
              "create_ticket",
              "check_ticket_status",
            ]
          }
        />
      </div>

      {/* ── VALIDATION MODAL ─────────────────────────────────────────────── */}
      {showValidationModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-sky-50 flex items-center justify-center">
                  <ShieldAlert className="w-4.5 h-4.5 text-sky-600" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">Workflow Validation</h3>
                  <p className="text-[11px] text-slate-500">Graph structure & rule check</p>
                </div>
              </div>
              <button
                onClick={() => setShowValidationModal(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5">
              {validationErrors && validationErrors.length === 0 ? (
                <div className="flex items-start gap-3 p-4 rounded-xl bg-emerald-50 border border-emerald-200">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="text-sm font-semibold text-emerald-800">All checks passed!</p>
                    <p className="text-xs text-emerald-700 mt-0.5">
                      No cycles detected. All paths are reachable from trigger. Condition branches are fully connected.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-slate-700 mb-2">
                    {validationErrors?.length} issue{(validationErrors?.length || 0) > 1 ? "s" : ""} found:
                  </p>
                  <div className="max-h-64 overflow-y-auto space-y-2 pr-1">
                    {validationErrors?.map((err, idx) => (
                      <div
                        key={idx}
                        className={`p-3 rounded-lg border text-xs ${
                          err.severity === "error"
                            ? "bg-rose-50 border-rose-200 text-rose-800"
                            : "bg-amber-50 border-amber-200 text-amber-800"
                        }`}
                      >
                        <p className="font-semibold">
                          {err.severity === "error" ? "⛔ " : "⚠️ "}
                          {err.code}
                        </p>
                        <p className="mt-0.5 opacity-90">{err.message}</p>
                        {err.node_id && (
                          <p className="mt-1 font-mono text-[10px] opacity-60">node: {err.node_id}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="px-5 py-3 bg-slate-50 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setShowValidationModal(false)}
                className="px-4 py-1.5 text-xs font-semibold rounded-lg bg-slate-900 text-white hover:bg-slate-700 transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
