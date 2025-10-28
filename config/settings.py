"""
Application settings and configuration
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Database
    database_url: str
    
    # Factorial API - supports both OAuth and API key auth
    # For OAuth (production):
    factorial_client_id: Optional[str] = None
    factorial_client_secret: Optional[str] = None
    factorial_auth_url: str = "https://api.factorialhr.com/oauth/authorize"
    factorial_token_url: str = "https://api.factorialhr.com/oauth/token"
    
    # For API key (staging/testing):
    factorial_api_key: Optional[str] = None  # x-api-key header
    
    # Common
    factorial_api_base: str = "https://api.factorialhr.com/api/2025-04-01"
    
    # App
    app_base_url: str = "http://localhost:3000"
    jwt_secret: str
    encryption_key: str
    
    # LLM Server
    llm_base_url: str
    llm_model: str = "llama3.1:8b-instruct"
    embedding_model: str = "bge-m3"
    
    # Redis
    redis_url: str = "redis://localhost:6379"
    
    # Security
    rate_limit_per_minute: int = 60
    max_tools_per_turn: int = 3
    tool_similarity_threshold: float = 0.7
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore"  # Ignore unknown env variables
    )
    
    @property
    def use_api_key_auth(self) -> bool:
        """Check if API key authentication is enabled"""
        return bool(self.factorial_api_key)
