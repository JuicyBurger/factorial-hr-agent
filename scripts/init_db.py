#!/usr/bin/env python3
"""
Database initialization script
Creates tables and initial data
"""
import os
import sys
import asyncio
from pathlib import Path

# Add the backend directory to Python path
sys.path.append(str(Path(__file__).parent.parent))

from config.settings import Settings
from db.models import get_db_connection
from llm.router import ToolRouter
from llm.client import LLMClient

async def init_database():
    """Initialize database with schema and initial data"""
    settings = Settings()
    
    print("🔧 Initializing database...")
    
    # Read and execute schema
    schema_path = Path(__file__).parent.parent / "db" / "schema.sql"
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # Execute schema
            cur.execute(schema_sql)
            conn.commit()
            print("✅ Database schema created")
    
    # Initialize LLM client and embed tools
    print("🤖 Embedding tools...")
    llm_client = LLMClient(settings.llm_base_url, settings.llm_model, settings.embedding_model)
    tool_router = ToolRouter(llm_client, settings.tool_similarity_threshold)
    
    try:
        await tool_router.embed_all_tools()
        print("✅ Tools embedded successfully")
    except Exception as e:
        print(f"⚠️  Tool embedding failed: {e}")
        print("   You can run this later with: python -m scripts.embed_tools")
    
    await llm_client.close()
    print("🎉 Database initialization complete!")

if __name__ == "__main__":
    asyncio.run(init_database())
