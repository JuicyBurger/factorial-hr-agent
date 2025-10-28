#!/usr/bin/env python3
"""
Tool embedding script
Embeds all tools in the registry for similarity search
"""
import os
import sys
import asyncio
from pathlib import Path

# Add the backend directory to Python path
sys.path.append(str(Path(__file__).parent.parent))

from config.settings import Settings
from llm.router import ToolRouter
from llm.client import LLMClient
from llm.tools import TOOL_SCHEMAS, TOOL_DESCRIPTIONS
import json
import psycopg2

async def embed_tools():
    """Embed all tools in the registry"""
    settings = Settings()
    
    print("🤖 Embedding tools...")
    
    # 0) Ensure tool_registry has all tools we plan to embed (upsert)
    try:
        namespace_map = {
            "toggle_clock": "attendance",
            "get_today_shift_status": "attendance",
            "get_attendance_history": "attendance",
            "whois": "employees",
            "list_employees": "employees",
            "get_employee_details": "employees"
        }
        with psycopg2.connect(dsn=settings.database_url) as conn:
            with conn.cursor() as cur:
                for name, schema in TOOL_SCHEMAS.items():
                    description = TOOL_DESCRIPTIONS.get(name, name)
                    namespace = namespace_map.get(name, "general")
                    cur.execute(
                        """
                        INSERT INTO tool_registry (name, namespace, description, schema)
                        VALUES (%s, %s, %s, %s::jsonb)
                        ON CONFLICT (name) DO UPDATE
                        SET namespace = EXCLUDED.namespace,
                            description = EXCLUDED.description,
                            schema = EXCLUDED.schema,
                            updated_at = now()
                        """,
                        (name, namespace, description, json.dumps(schema))
                    )
            conn.commit()
        print("✅ tool_registry synchronized")
    except Exception as e:
        print(f"❌ Failed to sync tool_registry: {e}")
        return
    
    # Initialize LLM client and router
    llm_client = LLMClient(settings.llm_base_url, settings.llm_model, settings.embedding_model)
    tool_router = ToolRouter(llm_client, settings.tool_similarity_threshold)
    
    try:
        # Test LLM connection
        if not await llm_client.health_check():
            print("❌ LLM server is not accessible")
            return
        
        print("✅ LLM server connected")
        
        # Embed all tools
        await tool_router.embed_all_tools()
        print("✅ All tools embedded successfully")
        
    except Exception as e:
        print(f"❌ Tool embedding failed: {e}")
        return
    
    finally:
        await llm_client.close()

if __name__ == "__main__":
    asyncio.run(embed_tools())
