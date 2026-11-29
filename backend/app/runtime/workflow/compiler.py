import re
import uuid
import logging
from typing import Dict, Any, List, Optional
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, AIMessage
from app.schemas.workflow import WorkflowGraph, GraphNode, GraphEdge
from app.runtime.tools.knowledge_tool import create_knowledge_tool

logger = logging.getLogger("agent_studio.graph_compiler")

VAR_REGEX = re.compile(r"\{\{([a-zA-Z0-9_.]+)\}\}")

def render_template(template_str: str, state_vars: Dict[str, Any]) -> str:
    """Safely interpolate {{variable_name}} templates from the state variables dict."""
    if not template_str or not isinstance(template_str, str):
        return template_str or ""

    def replace_match(match):
        var_name = match.group(1)
        val = state_vars.get(var_name)
        if val is None:
            parts = var_name.split(".")
            curr = state_vars
            for p in parts:
                if isinstance(curr, dict) and p in curr:
                    curr = curr[p]
                else:
                    curr = None
                    break
            val = curr
        return str(val) if val is not None else ""

    return VAR_REGEX.sub(replace_match, template_str)


from typing_extensions import TypedDict
from typing import Annotated
import operator

def merge_vars(a: Optional[dict], b: Optional[dict]) -> dict:
    merged = dict(a or {})
    if b:
        merged.update(b)
    return merged

def append_messages(a: Optional[list], b: Optional[list]) -> list:
    res = list(a or [])
    if b:
        res.extend(b)
    return res

class WorkflowGraphState(TypedDict, total=False):
    messages: Annotated[list, append_messages]
    vars: Annotated[dict, merge_vars]
    current_node_id: str

def evaluate_condition(check_val: str, rule: str, target_val: str) -> bool:
    check_str = str(check_val or "").strip().lower()
    target_str = str(target_val or "").strip().lower()

    if rule == "contains":
        return target_str in check_str
    elif rule == "does_not_contain":
        return target_str not in check_str
    elif rule == "equals":
        return check_str == target_str
    elif rule == "is_empty":
        return len(check_str) == 0
    elif rule == "is_not_empty":
        return len(check_str) > 0
    return False


def compile_workflow_to_graph(
    workflow: WorkflowGraph,
    agent_id: str,
    llm=None,
    tools: Optional[List[Any]] = None,
    checkpointer=None,
):
    """
    Compiles a Free-Form WorkflowGraph into an executable LangGraph StateGraph.
    Supports branching via Condition nodes ('yes' / 'no'), Actions, Knowledge, AI responses, and Replies.
    """
    builder = StateGraph(WorkflowGraphState)
    tool_map = {t.name: t for t in tools} if tools else {}

    nodes = workflow.nodes
    edges = workflow.edges

    if not nodes:
        async def pass_thru(state: dict):
            return state
        builder.add_node("start", pass_thru)
        builder.add_edge(START, "start")
        builder.add_edge("start", END)
        return builder.compile(checkpointer=checkpointer)

    node_map = {n.id: n for n in nodes}

    # Add each node into the StateGraph
    for node in nodes:
        node_id = node.id
        node_type = node.type
        step_config = node.config or {}

        if node_type == "trigger":
            def make_trigger(nid=node_id):
                async def trigger_fn(state: dict):
                    vars_dict = dict(state.get("vars", {}))
                    msgs = state.get("messages", [])
                    if msgs:
                        last = msgs[-1]
                        user_msg = last.content if hasattr(last, "content") else last.get("content", "") if isinstance(last, dict) else str(last)
                    else:
                        user_msg = ""
                    vars_dict["message"] = user_msg
                    vars_dict["system.user_message"] = user_msg
                    vars_dict["system.agent_id"] = agent_id
                    return {"vars": vars_dict, "current_node_id": nid}
                return trigger_fn
            builder.add_node(node_id, make_trigger())

        elif node_type == "knowledge":
            def make_knowledge(nid=node_id, cfg=step_config):
                top_k = cfg.get("top_k", 5)
                tool = create_knowledge_tool(agent_id=agent_id, top_k=top_k)

                async def knowledge_fn(state: dict):
                    vars_dict = dict(state.get("vars", {}))
                    query_tmpl = cfg.get("query", "{{message}}")
                    rendered_query = render_template(query_tmpl, vars_dict)
                    try:
                        results = await tool.ainvoke({"query": rendered_query})
                        vars_dict["knowledge.results"] = results
                        vars_dict["knowledge.has_matches"] = bool(results and "No relevant" not in results)
                    except Exception as e:
                        logger.error(f"Error in knowledge node: {e}")
                        vars_dict["knowledge.results"] = ""
                        vars_dict["knowledge.has_matches"] = False
                    return {"vars": vars_dict, "current_node_id": nid}
                return knowledge_fn
            builder.add_node(node_id, make_knowledge())

        elif node_type == "condition":
            def make_condition(nid=node_id, cfg=step_config):
                async def condition_fn(state: dict):
                    # Condition node itself just passes through state; routing is done via conditional edges
                    return {"current_node_id": nid}
                return condition_fn
            builder.add_node(node_id, make_condition())

        elif node_type == "action":
            def make_action(nid=node_id, cfg=step_config):
                action_name = cfg.get("action", "")
                args = cfg.get("args", {})

                async def action_fn(state: dict):
                    vars_dict = dict(state.get("vars", {}))
                    rendered_args = {k: render_template(str(v), vars_dict) for k, v in args.items()}

                    if action_name == "create_ticket" or "ticket" in action_name:
                        ticket_id = f"TICK-{uuid.uuid4().hex[:6].upper()}"
                        vars_dict["ticket.id"] = ticket_id
                        vars_dict["ticket.status"] = "Open"
                        vars_dict["ticket.latest"] = f"Support ticket #{ticket_id} created"
                    elif action_name in tool_map:
                        try:
                            res = await tool_map[action_name].ainvoke(rendered_args)
                            vars_dict[f"{action_name}.result"] = str(res)
                        except Exception as e:
                            vars_dict[f"{action_name}.result"] = f"Error: {e}"
                    else:
                        vars_dict["ticket.id"] = f"TICK-{uuid.uuid4().hex[:6].upper()}"
                        vars_dict["ticket.status"] = "Open"
                    return {"vars": vars_dict, "current_node_id": nid}
                return action_fn
            builder.add_node(node_id, make_action())

        elif node_type == "ai_response":
            def make_ai_response(nid=node_id, cfg=step_config):
                instr = cfg.get("instructions", "Answer concisely based on knowledge.")

                async def ai_response_fn(state: dict):
                    vars_dict = dict(state.get("vars", {}))
                    user_msg = vars_dict.get("message", "")
                    k_results = vars_dict.get("knowledge.results", "")

                    prompt = f"Instructions: {instr}\n\n"
                    if k_results:
                        prompt += f"Knowledge Base:\n{k_results}\n\n"
                    prompt += f"User message: {user_msg}"

                    if llm:
                        res = await llm.ainvoke([HumanMessage(content=prompt)])
                        ans = res.content if isinstance(res.content, str) else str(res.content)
                    else:
                        ans = f"Simulated response for: {user_msg}"

                    vars_dict["ai.response"] = ans
                    return {"vars": vars_dict, "current_node_id": nid}
                return ai_response_fn
            builder.add_node(node_id, make_ai_response())

        elif node_type == "reply":
            def make_reply(nid=node_id, cfg=step_config):
                text_tmpl = cfg.get("text", "{{ai.response}}")

                async def reply_fn(state: dict):
                    vars_dict = dict(state.get("vars", {}))
                    rendered = render_template(text_tmpl, vars_dict)
                    return {"messages": [AIMessage(content=rendered)], "current_node_id": nid}
                return reply_fn
            builder.add_node(node_id, make_reply())

    # Build Edges & Conditional Branching
    trigger_node = next((n for n in nodes if n.type == "trigger"), None)
    if trigger_node:
        builder.add_edge(START, trigger_node.id)

    # Group edges by source
    outgoing_edges: Dict[str, List[GraphEdge]] = {n.id: [] for n in nodes}
    for e in edges:
        if e.source in outgoing_edges:
            outgoing_edges[e.source].append(e)

    for node in nodes:
        node_id = node.id
        outs = outgoing_edges.get(node_id, [])

        if node.type == "condition":
            yes_target = next((e.target for e in outs if e.sourceHandle == "yes"), None)
            no_target = next((e.target for e in outs if e.sourceHandle == "no"), None)

            check_field = node.config.get("check", "message")
            rule = node.config.get("rule", "contains")
            target_val = node.config.get("value", "")

            def make_router(field=check_field, r=rule, val=target_val, yt=yes_target, nt=no_target):
                def route_fn(state: dict):
                    vars_dict = state.get("vars", {})
                    curr_val = str(vars_dict.get(field, ""))
                    passed = evaluate_condition(curr_val, r, val)
                    return "yes" if passed else "no"
                return route_fn

            branches = {}
            if yes_target:
                branches["yes"] = yes_target
            if no_target:
                branches["no"] = no_target

            if branches:
                builder.add_conditional_edges(node_id, make_router(), branches)
            else:
                builder.add_edge(node_id, END)

        elif node.type == "reply":
            # Reply nodes terminate the path
            builder.add_edge(node_id, END)

        else:
            if outs:
                for e in outs:
                    builder.add_edge(node_id, e.target)
            else:
                builder.add_edge(node_id, END)

    return builder.compile(checkpointer=checkpointer)
