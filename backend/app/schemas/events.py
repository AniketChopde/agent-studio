import json
from typing import Optional, List, Dict, Any

class SSEEvent:
    @staticmethod
    def run_started(run_id: str, conversation_id: str) -> str:
        return f"event: run_started\ndata: {json.dumps({'run_id': run_id, 'conversation_id': conversation_id})}\n\n"

    @staticmethod
    def token(text: str) -> str:
        return f"event: token\ndata: {json.dumps({'text': text})}\n\n"

    @staticmethod
    def tool_start(step_id: str, name: str, args: Any) -> str:
        return f"event: tool_start\ndata: {json.dumps({'step_id': step_id, 'name': name, 'args': args})}\n\n"

    @staticmethod
    def tool_end(step_id: str, name: str, result_preview: str, duration_ms: int) -> str:
        return f"event: tool_end\ndata: {json.dumps({'step_id': step_id, 'name': name, 'result_preview': result_preview, 'duration_ms': duration_ms})}\n\n"

    @staticmethod
    def retrieval(step_id: str, query: str, chunks: List[Dict[str, Any]]) -> str:
        return f"event: retrieval\ndata: {json.dumps({'step_id': step_id, 'query': query, 'chunks': chunks})}\n\n"

    @staticmethod
    def approval_required(run_id: str, tool: str, args: Any) -> str:
        return f"event: approval_required\ndata: {json.dumps({'run_id': run_id, 'tool': tool, 'args': args})}\n\n"

    @staticmethod
    def node_start(node_id: str, node_type: str, name: str) -> str:
        return f"event: node_start\ndata: {json.dumps({'node_id': node_id, 'type': node_type, 'name': name})}\n\n"

    @staticmethod
    def node_end(node_id: str, status: str = "success", duration_ms: int = 0, output_preview: str = "") -> str:
        return f"event: node_end\ndata: {json.dumps({'node_id': node_id, 'status': status, 'duration_ms': duration_ms, 'output_preview': output_preview})}\n\n"

    @staticmethod
    def done(message_id: str, input_tokens: int, output_tokens: int, latency_ms: int, citations: List[Any] = None) -> str:
        return f"event: done\ndata: {json.dumps({'message_id': message_id, 'input_tokens': input_tokens, 'output_tokens': output_tokens, 'latency_ms': latency_ms, 'citations': citations or []})}\n\n"

    @staticmethod
    def error(code: str, message: str) -> str:
        return f"event: error\ndata: {json.dumps({'code': code, 'message': message})}\n\n"
