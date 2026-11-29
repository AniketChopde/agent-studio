from typing import List, Dict, Any, Set
from pydantic import BaseModel
from app.schemas.workflow import WorkflowGraph, GraphNode

class WorkflowValidationError(BaseModel):
    node_id: str
    severity: str  # "error" | "warning"
    code: str
    message: str

def validate_workflow_graph(
    workflow: WorkflowGraph,
    agent_has_knowledge: bool = True,
    available_tools: Set[str] = None,
) -> List[WorkflowValidationError]:
    errors: List[WorkflowValidationError] = []
    available_tools = available_tools or set()

    nodes = workflow.nodes
    edges = workflow.edges

    if not nodes:
        errors.append(
            WorkflowValidationError(
                node_id="root",
                severity="error",
                code="EMPTY_WORKFLOW",
                message="Workflow must contain at least one Trigger step.",
            )
        )
        return errors

    node_map = {n.id: n for n in nodes}

    # 1. Unique IDs
    if len(node_map) != len(nodes):
        errors.append(
            WorkflowValidationError(
                node_id="root",
                severity="error",
                code="DUPLICATE_NODE_ID",
                message="Node IDs must be unique across the workflow.",
            )
        )

    # 2. Exactly one trigger
    triggers = [n for n in nodes if n.type == "trigger"]
    if len(triggers) == 0:
        errors.append(
            WorkflowValidationError(
                node_id="root",
                severity="error",
                code="MISSING_TRIGGER",
                message="Workflow must contain a Trigger node.",
            )
        )
    elif len(triggers) > 1:
        for t in triggers[1:]:
            errors.append(
                WorkflowValidationError(
                    node_id=t.id,
                    severity="error",
                    code="MULTIPLE_TRIGGERS",
                    message="Only one Trigger node is permitted per workflow.",
                )
            )

    trigger_id = triggers[0].id if triggers else None

    # 3. Edge endpoint validation
    adj: Dict[str, List[str]] = {n.id: [] for n in nodes}
    condition_out_handles: Dict[str, Set[str]] = {n.id: set() for n in nodes if n.type == "condition"}

    for edge in edges:
        if edge.source not in node_map:
            errors.append(
                WorkflowValidationError(
                    node_id="edge",
                    severity="error",
                    code="INVALID_EDGE_SOURCE",
                    message=f"Edge source '{edge.source}' does not exist.",
                )
            )
        if edge.target not in node_map:
            errors.append(
                WorkflowValidationError(
                    node_id="edge",
                    severity="error",
                    code="INVALID_EDGE_TARGET",
                    message=f"Edge target '{edge.target}' does not exist.",
                )
            )

        if edge.source in node_map and edge.target in node_map:
            adj[edge.source].append(edge.target)
            if edge.source in condition_out_handles and edge.sourceHandle:
                condition_out_handles[edge.source].add(edge.sourceHandle)

    # 4. Condition handle validation (must connect both yes and no)
    for c_id, handles in condition_out_handles.items():
        if "yes" not in handles or "no" not in handles:
            errors.append(
                WorkflowValidationError(
                    node_id=c_id,
                    severity="error",
                    code="INCOMPLETE_CONDITION",
                    message="Connect both Yes and No handles of the Condition node.",
                )
            )

    # 5. Cycle detection via DFS
    visited = {}  # 0 = unvisited, 1 = visiting, 2 = visited
    has_cycle = False

    def dfs(curr: str):
        nonlocal has_cycle
        visited[curr] = 1
        for nxt in adj.get(curr, []):
            if visited.get(nxt) == 1:
                has_cycle = True
                errors.append(
                    WorkflowValidationError(
                        node_id=curr,
                        severity="error",
                        code="CYCLE_DETECTED",
                        message="Workflow cannot contain loops or cycles.",
                    )
                )
            elif visited.get(nxt, 0) == 0:
                dfs(nxt)
        visited[curr] = 2

    for n in nodes:
        if visited.get(n.id, 0) == 0:
            dfs(n.id)

    # 6. Reachability from Trigger
    if trigger_id and not has_cycle:
        reachable = set()
        def mark_reachable(curr: str):
            reachable.add(curr)
            for nxt in adj.get(curr, []):
                if nxt not in reachable:
                    mark_reachable(nxt)

        mark_reachable(trigger_id)
        for n in nodes:
            if n.id not in reachable:
                errors.append(
                    WorkflowValidationError(
                        node_id=n.id,
                        severity="warning",
                        code="UNREACHABLE_NODE",
                        message=f"Step '{n.name}' cannot be reached from the Trigger.",
                    )
                )

    # 7. Semantic checks on nodes
    for n in nodes:
        if n.type == "knowledge" and not agent_has_knowledge:
            errors.append(
                WorkflowValidationError(
                    node_id=n.id,
                    severity="warning",
                    code="NO_KNOWLEDGE_DOCUMENTS",
                    message="Knowledge base has no ready documents uploaded.",
                )
            )

        if n.type == "action":
            action_tool = n.config.get("action")
            if not action_tool:
                errors.append(
                    WorkflowValidationError(
                        node_id=n.id,
                        severity="error",
                        code="MISSING_ACTION_TOOL",
                        message="Please select an action tool for this step.",
                    )
                )
            elif available_tools and action_tool not in available_tools:
                errors.append(
                    WorkflowValidationError(
                        node_id=n.id,
                        severity="warning",
                        code="TOOL_NOT_ENABLED",
                        message=f"Enable tool '{action_tool}' in Actions before enabling the workflow.",
                    )
                )

    return errors

# Backward compatibility alias
validate_workflow = validate_workflow_graph
