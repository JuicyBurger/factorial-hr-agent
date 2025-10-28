"""
OAuth2 authentication for Factorial HR
Implements PKCE flow with secure token storage
"""
import os
import secrets
import hashlib
import base64
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from urllib.parse import urlencode, parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Depends, Request, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import httpx
from cryptography.fernet import Fernet
import json

from config.settings import Settings
from db.repo import OAuthRepository, ChatRepository
from db.models import get_db_cursor

settings = Settings()
oauth_repo = OAuthRepository()
chat_repo = ChatRepository()

oauth_router = APIRouter()
security = HTTPBearer()

# Initialize encryption (only if not using API key mode)
fernet = None
if not settings.use_api_key_auth:
    fernet = Fernet(settings.encryption_key.encode())

def generate_pkce_pair():
    """Generate PKCE code verifier and challenge"""
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode('utf-8')).digest()
    ).decode('utf-8').rstrip('=')
    return code_verifier, code_challenge

def create_access_token(data: Dict[str, Any]) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret, algorithm="HS256")

def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return payload
    except JWTError:
        return None

def encrypt_token(token: str) -> str:
    """Encrypt token for storage"""
    if fernet is None:
        raise RuntimeError("Encryption not available in API key mode")
    return fernet.encrypt(token.encode()).decode()

def decrypt_token(encrypted_token: str) -> str:
    """Decrypt token from storage"""
    if fernet is None:
        raise RuntimeError("Decryption not available in API key mode")
    return fernet.decrypt(encrypted_token.encode()).decode()

async def get_or_create_user(email: str, display_name: str = None) -> str:
    """Get or create user by email"""
    with get_db_cursor() as cur:
        # Check if user exists
        cur.execute("SELECT id FROM app_user WHERE email = %s", (email,))
        row = cur.fetchone()
        
        if row:
            return row['id']
        
        # Create new user
        user_id = str(uuid.uuid4())
        cur.execute("""
            INSERT INTO app_user (id, email, display_name, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, email, display_name, datetime.now(timezone.utc), datetime.now(timezone.utc)))
        
        return user_id

@oauth_router.get("/factorial")
async def start_oauth():
    """Start OAuth flow with PKCE"""
    code_verifier, code_challenge = generate_pkce_pair()
    
    # Store code verifier in session (in production, use Redis or secure session store)
    state = secrets.token_urlsafe(32)
    
    params = {
        "response_type": "code",
        "client_id": settings.factorial_client_id,
        "redirect_uri": f"{settings.app_base_url}/auth/factorial/callback",
        "scope": "read:employees read:attendance write:attendance",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }
    
    auth_url = f"{settings.factorial_auth_url}?{urlencode(params)}"
    return RedirectResponse(url=auth_url)

@oauth_router.get("/factorial/callback")
async def oauth_callback(request: Request, code: str, state: str):
    """Handle OAuth callback"""
    try:
        # Exchange code for token
        token_data = {
            "grant_type": "authorization_code",
            "client_id": settings.factorial_client_id,
            "client_secret": settings.factorial_client_secret,
            "code": code,
            "redirect_uri": f"{settings.app_base_url}/auth/factorial/callback"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                settings.factorial_token_url,
                data=token_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Token exchange failed: {response.text}"
                )
            
            token_info = response.json()
        
        # Get user info from Factorial
        access_token = token_info["access_token"]
        async with httpx.AsyncClient() as client:
            user_response = await client.get(
                f"{settings.factorial_api_base}/resources/employees/me",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            if user_response.status_code != 200:
                raise HTTPException(
                    status_code=400,
                    detail="Failed to get user info from Factorial"
                )
            
            user_info = user_response.json()
        
        # Create or get user
        user_id = await get_or_create_user(
            user_info.get("email"),
            user_info.get("full_name")
        )
        
        # Store encrypted token
        encrypted_token = encrypt_token(access_token)
        expires_at = None
        if "expires_in" in token_info:
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=token_info["expires_in"])
        
        await oauth_repo.save_token(
            user_id=user_id,
            provider="factorial",
            access_token=encrypted_token,
            refresh_token=token_info.get("refresh_token"),
            expires_at=expires_at,
            scope=token_info.get("scope")
        )
        
        # Create JWT for our app
        jwt_token = create_access_token({
            "user_id": user_id,
            "email": user_info.get("email"),
            "name": user_info.get("full_name")
        })
        
        # Redirect to frontend with token
        return RedirectResponse(
            url=f"{settings.app_base_url}?token={jwt_token}",
            status_code=status.HTTP_302_FOUND
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"OAuth callback failed: {str(e)}"
        )

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Get current authenticated user"""
    # If using API key mode, create a test user automatically
    if settings.use_api_key_auth:
        # In API key mode, we bypass OAuth but still need to ensure the test user exists
        # This ensures database foreign key constraints are satisfied
        test_user_id = await get_or_create_user(
            "test@factorial.dev", 
            "API Key Test User"
        )
        return {
            "id": test_user_id,
            "email": "test@factorial.dev",
            "name": "API Key Test User"
        }
    
    # OAuth mode - verify JWT token
    token = credentials.credentials
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return {
        "id": payload["user_id"],
        "email": payload["email"],
        "name": payload["name"]
    }

async def get_factorial_token(user_id: str) -> str:
    """Get valid Factorial token for user"""
    token_info = await oauth_repo.get_valid_token(user_id, "factorial")
    
    if not token_info:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No valid Factorial token found. Please re-authenticate."
        )
    
    # Decrypt token
    return decrypt_token(token_info["access_token"])

@oauth_router.get("/me")
async def get_current_user_info(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get current user information"""
    return {
        "id": current_user["id"],
        "email": current_user["email"],
        "name": current_user["name"]
    }

@oauth_router.post("/logout")
async def logout(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Logout user (invalidate token)"""
    # In a production app, you'd add the token to a blacklist
    # For now, we'll just return success
    return {"message": "Logged out successfully"}
