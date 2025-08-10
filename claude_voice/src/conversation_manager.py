# voice/conversation_manager.py
import json
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class MessageType(Enum):
    USER = "user"
    ASSISTANT = "assistant" 
    SYSTEM = "system"
    TOOL = "tool"
    FUNCTION = "function"

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Dict[str, Any]
    result: Optional[Any] = None
    status: str = "pending"  # pending, success, error
    duration: Optional[float] = None
    reasoning: Optional[str] = None

@dataclass
class ConversationMessage:
    role: MessageType
    content: str
    timestamp: float
    tool_calls: Optional[List[ToolCall]] = None
    metadata: Optional[Dict[str, Any]] = None

class ConversationManager:
    def __init__(self, max_turns: int = 20):
        self.messages: List[ConversationMessage] = []
        self.max_turns = max_turns
        self.conversation_id = f"conv_{int(time.time())}"
        
    def add_user_message(self, content: str) -> ConversationMessage:
        """Add a user message to the conversation"""
        msg = ConversationMessage(
            role=MessageType.USER,
            content=content,
            timestamp=time.time()
        )
        self.messages.append(msg)
        self._trim_if_needed()
        return msg
    
    def add_assistant_message(self, content: str, tool_calls: List[ToolCall] = None) -> ConversationMessage:
        """Add an assistant message with optional tool calls"""
        msg = ConversationMessage(
            role=MessageType.ASSISTANT,
            content=content,
            timestamp=time.time(),
            tool_calls=tool_calls or []
        )
        self.messages.append(msg)
        self._trim_if_needed()
        return msg
    
    def add_system_message(self, content: str) -> ConversationMessage:
        """Add a system message"""
        msg = ConversationMessage(
            role=MessageType.SYSTEM,
            content=content,
            timestamp=time.time()
        )
        self.messages.append(msg)
        return msg
    
    def add_tool_result(self, tool_call_id: str, result: Any, status: str = "success"):
        """Update a tool call with its result"""
        for msg in reversed(self.messages):
            if msg.tool_calls:
                for tool_call in msg.tool_calls:
                    if tool_call.id == tool_call_id:
                        tool_call.result = result
                        tool_call.status = status
                        logger.debug(f"Updated tool call {tool_call_id} with result")
                        return
        logger.warning(f"Tool call {tool_call_id} not found for result update")
    
    def reset_conversation(self):
        """Reset the conversation history"""
        self.messages.clear()
        self.conversation_id = f"conv_{int(time.time())}"
        logger.info(f"Reset conversation, new ID: {self.conversation_id}")
    
    def get_context_for_llm(self) -> List[Dict[str, Any]]:
        """Get conversation formatted for LLM with tool context"""
        llm_messages = []
        
        for msg in self.messages:
            # Basic message
            llm_msg = {
                "role": msg.role.value,
                "content": msg.content,
                "timestamp": msg.timestamp
            }
            
            # Add tool calls if present
            if msg.tool_calls:
                llm_msg["tool_calls"] = []
                for tool_call in msg.tool_calls:
                    tool_data = {
                        "id": tool_call.id,
                        "name": tool_call.name,
                        "arguments": tool_call.arguments,
                        "status": tool_call.status
                    }
                    if tool_call.result:
                        tool_data["result"] = tool_call.result
                    if tool_call.reasoning:
                        tool_data["reasoning"] = tool_call.reasoning
                    llm_msg["tool_calls"].append(tool_data)
            
            llm_messages.append(llm_msg)
        
        return llm_messages
    
    def get_conversation_context(self) -> Dict[str, Any]:
        """Get a summary of the conversation for context"""
        user_messages = [msg for msg in self.messages if msg.role == MessageType.USER]
        assistant_messages = [msg for msg in self.messages if msg.role == MessageType.ASSISTANT]
        tool_calls = []
        
        for msg in self.messages:
            if msg.tool_calls:
                tool_calls.extend(msg.tool_calls)
        
        return {
            "conversation_id": self.conversation_id,
            "total_messages": len(self.messages),
            "user_messages": len(user_messages),
            "assistant_messages": len(assistant_messages),
            "tool_calls": len(tool_calls),
            "started_at": self.messages[0].timestamp if self.messages else None
        }
    
    # Add these methods for compatibility with your existing code
    def get_messages_for_llm(self) -> List[Dict[str, Any]]:
        """Alias for get_context_for_llm for compatibility"""
        return self.get_context_for_llm()
    
    def add_message(self, role: str, content: str, tool_calls=None, tool_call_id=None, name=None):
        """Compatibility method for existing code"""
        if role == "user":
            return self.add_user_message(content)
        elif role == "assistant":
            # Convert tool_calls to our ToolCall format if needed
            converted_tool_calls = []
            if tool_calls:
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        tool_call = ToolCall(
                            id=tc.get("id", f"call_{int(time.time())}"),
                            name=tc.get("function", {}).get("name", "unknown"),
                            arguments=tc.get("function", {}).get("arguments", {}),
                            status="pending"
                        )
                        converted_tool_calls.append(tool_call)
            return self.add_assistant_message(content, converted_tool_calls)
        elif role == "system":
            return self.add_system_message(content)
        else:
            # For tool messages, just add as assistant message with metadata
            return self.add_assistant_message(f"Tool result: {content}")
    
    def get_recent_messages(self, count: int = 10) -> List[ConversationMessage]:
        """Get the most recent messages"""
        return self.messages[-count:]
    
    def _trim_if_needed(self):
        """Trim conversation to stay within limits"""
        if len(self.messages) > self.max_turns * 2:
            # Keep system messages if present
            system_msgs = [m for m in self.messages if m.role == MessageType.SYSTEM]
            other_msgs = [m for m in self.messages if m.role != MessageType.SYSTEM]
            
            # Keep most recent messages
            keep_count = self.max_turns * 2 - len(system_msgs)
            self.messages = system_msgs + other_msgs[-keep_count:]
            logger.info(f"Trimmed conversation to {len(self.messages)} messages")