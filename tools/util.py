"""
Utility functions for tool operations
"""
import os
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from dateutil import tz
import httpx
from config.settings import Settings
from auth.oauth import get_factorial_token

settings = Settings()

def ensure_iso_taipei(time_str: str) -> str:
    """Convert time string to ISO format with Asia/Taipei timezone"""
    if not time_str or time_str.lower() == "now":
        return datetime.now(tz=tz.gettz("Asia/Taipei")).isoformat()
    
    # If already ISO format, return as is
    if "T" in time_str and ("+" in time_str or "Z" in time_str):
        return time_str
    
    # Try to parse and convert to Asia/Taipei
    try:
        dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            # Assume local time and convert to Asia/Taipei
            dt = dt.replace(tzinfo=tz.gettz("Asia/Taipei"))
        return dt.isoformat()
    except ValueError:
        # Fallback to current time
        return datetime.now(tz=tz.gettz("Asia/Taipei")).isoformat()

def get_user_timezone(user_id: str) -> str:
    """Get user's timezone from database"""
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT time_zone FROM app_user WHERE id = %s", (user_id,))
            row = cur.fetchone()
            return row['time_zone'] if row and row['time_zone'] else 'UTC'
    except Exception:
        return 'UTC'

def convert_to_user_timezone(dt: datetime, user_timezone: str) -> str:
    """Convert datetime to user's timezone"""
    try:
        user_tz = tz.gettz(user_timezone)
        if user_tz:
            return dt.astimezone(user_tz).isoformat()
        return dt.isoformat()
    except Exception:
        return dt.isoformat()

def validate_required_args(args: Dict[str, Any], required_fields: list) -> None:
    """Validate that required arguments are present"""
    missing = [field for field in required_fields if field not in args or not args[field]]
    if missing:
        raise ValueError(f"Missing required arguments: {', '.join(missing)}")

def validate_enum_value(value: Any, enum_values: list, field_name: str) -> None:
    """Validate that value is in allowed enum values"""
    if value is not None and value not in enum_values:
        raise ValueError(f"{field_name} must be one of: {', '.join(enum_values)}")

def validate_date_format(date_str: str, field_name: str) -> None:
    """Validate date string format (YYYY-MM-DD)"""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format")

def validate_coordinates(lat: float, lng: float) -> None:
    """Validate GPS coordinates"""
    if lat is not None and (lat < -90 or lat > 90):
        raise ValueError("Latitude must be between -90 and 90")
    if lng is not None and (lng < -180 or lng > 180):
        raise ValueError("Longitude must be between -180 and 180")

def format_error_message(error: Exception, tool_name: str) -> str:
    """Format error message for user display"""
    error_str = str(error)
    
    # Common error patterns and user-friendly messages
    if "401" in error_str or "unauthorized" in error_str.lower():
        return "❌ Authentication failed. Please reconnect your Factorial account."
    elif "403" in error_str or "forbidden" in error_str.lower():
        return "❌ You don't have permission to perform this action."
    elif "404" in error_str or "not found" in error_str.lower():
        return "❌ The requested resource was not found."
    elif "validation" in error_str.lower():
        return f"❌ Invalid input for {tool_name}. Please check your request."
    elif "timeout" in error_str.lower():
        return "❌ Request timed out. Please try again."
    else:
        return f"❌ {tool_name} failed: {error_str}"

def create_idempotency_key(user_id: str, tool_name: str, args: Dict[str, Any]) -> str:
    """Create idempotency key for request deduplication"""
    import hashlib
    
    # Create a hash of user_id + tool_name + args
    key_data = f"{user_id}:{tool_name}:{json.dumps(args, sort_keys=True)}"
    return hashlib.sha256(key_data.encode()).hexdigest()[:16]

def sanitize_user_input(text: str) -> str:
    """Sanitize user input to prevent injection attacks"""
    if not text:
        return ""
    
    # Remove potentially dangerous characters
    dangerous_chars = ['<', '>', '"', "'", '&', ';', '|', '`', '$']
    for char in dangerous_chars:
        text = text.replace(char, '')
    
    # Limit length
    return text[:1000] if len(text) > 1000 else text

def format_tool_response(success: bool, message: str, data: Any = None) -> Dict[str, Any]:
    """Format standardized tool response"""
    response = {
        "success": success,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    if data is not None:
        response["data"] = data
    
    return response
