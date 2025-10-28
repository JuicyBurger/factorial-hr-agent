"""
Database models and connection management
"""
import os
import json
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import uuid

def get_db_connection():
    """Get database connection"""
    return psycopg2.connect(
        dsn=os.environ["DATABASE_URL"],
        cursor_factory=RealDictCursor
    )

@contextmanager
def get_db_cursor():
    """Context manager for database cursor"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

class ChatMessage:
    """Chat message model"""
    
    @staticmethod
    async def save(thread_id: str, role: str, content: Dict[str, Any]) -> str:
        """Save a chat message"""
        message_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        with get_db_cursor() as cur:
            cur.execute("""
                INSERT INTO chat_message (id, thread_id, role, content, created_at)
                VALUES (%s, %s, %s, %s, %s)
            """, (message_id, thread_id, role, json.dumps(content), now))
            # Bump thread updated_at timestamp
            cur.execute("""
                UPDATE chat_thread SET updated_at = %s WHERE id = %s
            """, (now, thread_id))
        return message_id
    
    @staticmethod
    async def get_thread_messages(thread_id: str, user_id: str) -> List[Dict]:
        """Get messages for a thread"""
        with get_db_cursor() as cur:
            cur.execute("""
                SELECT cm.*, ct.user_id
                FROM chat_message cm
                JOIN chat_thread ct ON cm.thread_id = ct.id
                WHERE cm.thread_id = %s AND ct.user_id = %s
                ORDER BY cm.created_at ASC
            """, (thread_id, user_id))
            return [dict(row) for row in cur.fetchall()]

class ToolCall:
    """Tool call model"""
    
    @staticmethod
    async def save(thread_id: str, call_id: str, tool_name: str, args: Dict[str, Any], status: str) -> None:
        """Save a tool call"""
        with get_db_cursor() as cur:
            cur.execute("""
                INSERT INTO tool_call (id, thread_id, tool_name, args, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (call_id, thread_id, tool_name, json.dumps(args), status, datetime.now(timezone.utc)))
    
    @staticmethod
    async def update(call_id: str, status: str, result: Optional[Dict], error: Optional[str]) -> None:
        """Update tool call result"""
        with get_db_cursor() as cur:
            cur.execute("""
                UPDATE tool_call 
                SET status = %s, result = %s, updated_at = %s
                WHERE id = %s
            """, (status, json.dumps(result) if result else None, datetime.now(timezone.utc), call_id))

class ChatThread:
    """Chat thread model"""
    
    @staticmethod
    async def create(user_id: str, title: Optional[str] = None) -> str:
        """Create a new chat thread"""
        thread_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute("""
                INSERT INTO chat_thread (id, user_id, title, created_at)
                VALUES (%s, %s, %s, %s)
            """, (thread_id, user_id, title, datetime.now(timezone.utc)))
        return thread_id
    
    @staticmethod
    async def get_user_threads(user_id: str) -> List[Dict]:
        """Get user's chat threads"""
        with get_db_cursor() as cur:
            cur.execute("""
                SELECT id, title, created_at, updated_at
                FROM chat_thread
                WHERE user_id = %s
                ORDER BY updated_at DESC
            """, (user_id,))
            return [dict(row) for row in cur.fetchall()]
    
    @staticmethod
    async def ensure_title(thread_id: str, title: str) -> None:
        """Set title for thread if not already set"""
        with get_db_cursor() as cur:
            cur.execute("""
                UPDATE chat_thread
                SET title = COALESCE(NULLIF(title, ''), %s)
                WHERE id = %s
            """, (title, thread_id))
    
    @staticmethod
    async def delete(thread_id: str, user_id: str) -> bool:
        """Delete a thread (and cascade to messages/tools via FK)"""
        with get_db_cursor() as cur:
            cur.execute("""
                DELETE FROM chat_thread
                WHERE id = %s AND user_id = %s
            """, (thread_id, user_id))
            return cur.rowcount > 0

class OAuthToken:
    """OAuth token model"""
    
    @staticmethod
    async def save(user_id: str, provider: str, access_token: str, refresh_token: Optional[str], 
                   expires_at: Optional[datetime], scope: Optional[str]) -> None:
        """Save OAuth token"""
        with get_db_cursor() as cur:
            # Delete existing token for this user/provider
            cur.execute("DELETE FROM oauth_token WHERE user_id = %s AND provider = %s", (user_id, provider))
            
            # Insert new token
            cur.execute("""
                INSERT INTO oauth_token (id, user_id, provider, access_token, refresh_token, expires_at, scope, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (str(uuid.uuid4()), user_id, provider, access_token, refresh_token, 
                  expires_at, scope, datetime.now(timezone.utc), datetime.now(timezone.utc)))
    
    @staticmethod
    async def get_valid_token(user_id: str, provider: str) -> Optional[Dict]:
        """Get valid OAuth token for user"""
        with get_db_cursor() as cur:
            cur.execute("""
                SELECT access_token, refresh_token, expires_at, scope
                FROM oauth_token
                WHERE user_id = %s AND provider = %s AND (expires_at IS NULL OR expires_at > %s)
                ORDER BY created_at DESC
                LIMIT 1
            """, (user_id, provider, datetime.now(timezone.utc)))
            row = cur.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    async def refresh_token(user_id: str, provider: str, new_access_token: str, 
                           new_refresh_token: Optional[str], new_expires_at: Optional[datetime]) -> None:
        """Refresh OAuth token"""
        with get_db_cursor() as cur:
            cur.execute("""
                UPDATE oauth_token 
                SET access_token = %s, refresh_token = %s, expires_at = %s, updated_at = %s
                WHERE user_id = %s AND provider = %s
            """, (new_access_token, new_refresh_token, new_expires_at, 
                  datetime.now(timezone.utc), user_id, provider))
