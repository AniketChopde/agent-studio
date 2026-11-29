from typing import List
from langchain_core.messages import BaseMessage

def last_n_turns(messages: List[BaseMessage], n: int) -> List[BaseMessage]:
    """
    Turn-correct trimming; applied in before_model hook without mutating checkpoint.
    Preserves tool_call / ToolMessage pairs by always slicing from a HumanMessage.
    """
    human_indices = [i for i, m in enumerate(messages) if m.type == "human"]
    if len(human_indices) <= n:
        return messages
    start_index = human_indices[-n]
    return messages[start_index:]
