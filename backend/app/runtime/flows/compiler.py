import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage, AIMessage

logger = logging.getLogger("agent_studio.flow_compiler")

def compile_flow_graph(flow_definition: Dict[str, Any], llm=None):
    """
    Compiles a deterministic flow JSON into a LangGraph StateGraph.
    Nodes: start, llm, condition, approval, end.
    """
    nodes = flow_definition.get("nodes", [])
    edges = flow_definition.get("edges", [])

    builder = StateGraph(dict)

    for node in nodes:
        node_id = node.get("id")
        node_type = node.get("type")
        config = node.get("data", {})

        if node_type in ("start", "trigger"):
            async def start_fn(state: dict):
                return state
            builder.add_node(node_id, start_fn)

        elif node_type == "knowledge":
            async def knowledge_fn(state: dict):
                query = state.get("message") or state.get("input", "")
                return {"knowledge_context": f"Retrieved context for: {query}"}
            builder.add_node(node_id, knowledge_fn)

        elif node_type in ("llm", "ai_agent"):
            prompt_template = config.get("prompt", "{input}")
            async def llm_fn(state: dict):
                query = state.get("message") or state.get("input", "")
                ctx = state.get("knowledge_context", "")
                full_input = f"{query}\n\nContext:\n{ctx}" if ctx else query
                if llm:
                    res = await llm.ainvoke([HumanMessage(content=full_input)])
                    text = res.content if isinstance(res.content, str) else str(res.content)
                    return {"llm_output": text, "response": text}
                return {"llm_output": f"Simulated output for {query}", "response": f"Simulated output for {query}"}
            builder.add_node(node_id, llm_fn)

        elif node_type == "tool":
            tool_name = config.get("tool_name", "generic_tool")
            async def tool_fn(state: dict):
                return {"tool_output": f"Executed {tool_name}"}
            builder.add_node(node_id, tool_fn)

        elif node_type == "approval":
            # LangGraph human-in-the-loop pause
            from langgraph.types import interrupt
            async def approval_fn(state: dict):
                decision = interrupt({"action": "approval_required", "details": state})
                return {"approval_decision": decision}
            builder.add_node(node_id, approval_fn)

        else:
            async def default_fn(state: dict):
                return state
            builder.add_node(node_id, default_fn)

    # Add edges
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source and target:
            builder.add_edge(source, target)

    if nodes:
        first_node = nodes[0]["id"]
        last_node = nodes[-1]["id"]
        builder.add_edge(START, first_node)
        builder.add_edge(last_node, END)

    return builder.compile()
