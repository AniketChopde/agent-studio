import pytest
from app.schemas.workflow import WorkflowGraph, GraphNode, GraphEdge, NodePosition
from app.services.workflow_validation import validate_workflow_graph
from app.runtime.workflow.compiler import compile_workflow_to_graph

def test_graph_validation_valid():
    graph = WorkflowGraph(
        nodes=[
            GraphNode(id="n1", type="trigger", name="Message received", position=NodePosition(x=0, y=100)),
            GraphNode(id="n2", type="reply", name="Send reply", position=NodePosition(x=300, y=100), config={"text": "Hi!"}),
        ],
        edges=[
            GraphEdge(id="e1", source="n1", target="n2"),
        ]
    )
    errors = validate_workflow_graph(graph)
    assert len(errors) == 0

def test_graph_validation_cycle_detection():
    graph = WorkflowGraph(
        nodes=[
            GraphNode(id="n1", type="trigger", name="Trigger", position=NodePosition(x=0, y=0)),
            GraphNode(id="n2", type="knowledge", name="Knowledge", position=NodePosition(x=200, y=0)),
        ],
        edges=[
            GraphEdge(id="e1", source="n1", target="n2"),
            GraphEdge(id="e2", source="n2", target="n1"),  # Cycle!
        ]
    )
    errors = validate_workflow_graph(graph)
    assert any(e.code == "CYCLE_DETECTED" for e in errors)

def test_graph_condition_handles():
    graph = WorkflowGraph(
        nodes=[
            GraphNode(id="n1", type="trigger", name="Trigger", position=NodePosition(x=0, y=0)),
            GraphNode(id="n2", type="condition", name="Condition", position=NodePosition(x=200, y=0)),
            GraphNode(id="n3", type="reply", name="Reply Yes", position=NodePosition(x=400, y=0)),
        ],
        edges=[
            GraphEdge(id="e1", source="n1", target="n2"),
            GraphEdge(id="e2", source="n2", sourceHandle="yes", target="n3"),
            # Missing "no" handle!
        ]
    )
    errors = validate_workflow_graph(graph)
    assert any(e.code == "INCOMPLETE_CONDITION" for e in errors)

@pytest.mark.asyncio
async def test_graph_compiler_execution_routing():
    # Ticket Router workflow test
    graph = WorkflowGraph(
        enabled=True,
        nodes=[
            GraphNode(id="n1", type="trigger", name="Trigger", position=NodePosition(x=0, y=100)),
            GraphNode(id="n2", type="condition", name="Check Helpdesk", position=NodePosition(x=200, y=100), config={"check": "message", "rule": "contains", "value": "helpdesk"}),
            GraphNode(id="n3", type="action", name="Create Ticket", position=NodePosition(x=400, y=0), config={"action": "create_ticket"}),
            GraphNode(id="n4", type="reply", name="Confirm Ticket", position=NodePosition(x=600, y=0), config={"text": "Ticket created: {{ticket.id}}"}),
            GraphNode(id="n5", type="reply", name="Default Reply", position=NodePosition(x=400, y=200), config={"text": "General answer"}),
        ],
        edges=[
            GraphEdge(id="e1", source="n1", target="n2"),
            GraphEdge(id="e2", source="n2", sourceHandle="yes", target="n3"),
            GraphEdge(id="e3", source="n3", target="n4"),
            GraphEdge(id="e4", source="n2", sourceHandle="no", target="n5"),
        ]
    )
    compiled = compile_workflow_to_graph(graph, agent_id="test_agent")

    # Test Branch 1 (Yes -> Ticket created)
    res_ticket = await compiled.ainvoke({"messages": [{"role": "user", "content": "I need helpdesk support"}]})
    assert "ticket.id" in res_ticket["vars"]
    assert "Ticket created: TICK-" in res_ticket["messages"][-1].content

    # Test Branch 2 (No -> General answer)
    res_general = await compiled.ainvoke({"messages": [{"role": "user", "content": "What is the weather?"}]})
    assert res_general["messages"][-1].content == "General answer"
