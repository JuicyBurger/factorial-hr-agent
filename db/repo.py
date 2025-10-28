"""
Repository layer for database operations
"""
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import uuid
from db.models import get_db_cursor, ChatMessage, ToolCall, ChatThread, OAuthToken

class ChatRepository:
    """Repository for chat-related database operations"""
    
    async def save_message(self, thread_id: str, role: str, content: Dict[str, Any]) -> str:
        """Save a chat message"""
        return await ChatMessage.save(thread_id, role, content)
    
    async def get_thread_messages(self, thread_id: str, user_id: str) -> List[Dict]:
        """Get messages for a thread"""
        return await ChatMessage.get_thread_messages(thread_id, user_id)
    
    async def save_tool_call(self, thread_id: str, call_id: str, tool_name: str, 
                            args: Dict[str, Any], status: str) -> None:
        """Save a tool call"""
        await ToolCall.save(thread_id, call_id, tool_name, args, status)
    
    async def update_tool_call(self, call_id: str, status: str, result: Optional[Dict], 
                              error: Optional[str]) -> None:
        """Update tool call result"""
        await ToolCall.update(call_id, status, result, error)
    
    async def get_user_threads(self, user_id: str) -> List[Dict]:
        """Get user's chat threads"""
        return await ChatThread.get_user_threads(user_id)
    
    async def create_thread(self, user_id: str, title: Optional[str] = None) -> str:
        """Create a new chat thread"""
        return await ChatThread.create(user_id, title)
    
    async def ensure_thread_title(self, thread_id: str, title: str) -> None:
        """Set title for thread if not already set"""
        await ChatThread.ensure_title(thread_id, title)
    
    async def delete_thread(self, thread_id: str, user_id: str) -> bool:
        """Delete a thread"""
        return await ChatThread.delete(thread_id, user_id)

class OAuthRepository:
    """Repository for OAuth token operations"""
    
    async def save_token(self, user_id: str, provider: str, access_token: str, 
                        refresh_token: Optional[str], expires_at: Optional[datetime], 
                        scope: Optional[str]) -> None:
        """Save OAuth token"""
        await OAuthToken.save(user_id, provider, access_token, refresh_token, expires_at, scope)
    
    async def get_valid_token(self, user_id: str, provider: str) -> Optional[Dict]:
        """Get valid OAuth token for user"""
        return await OAuthToken.get_valid_token(user_id, provider)
    
    async def refresh_token(self, user_id: str, provider: str, new_access_token: str, 
                           new_refresh_token: Optional[str], new_expires_at: Optional[datetime]) -> None:
        """Refresh OAuth token"""
        await OAuthToken.refresh_token(user_id, provider, new_access_token, new_refresh_token, new_expires_at)
