"""
Embeddings-based tool router for selecting relevant tools
Uses pgvector for similarity search at scale
"""
import os
import numpy as np
from typing import List, Dict, Any, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
from pgvector.psycopg2 import register_vector
from llm.client import LLMClient
from config.settings import Settings

class ToolRouter:
    """Router for selecting relevant tools based on user input"""
    
    def __init__(self, llm_client: LLMClient, similarity_threshold: float = 0.7):
        self.llm_client = llm_client
        self.similarity_threshold = similarity_threshold
        self.settings = Settings()
    
    async def shortlist_tools(self, user_text: str, top_k: int = 6, user_id: str = None) -> List[str]:
        """Select relevant tools using embeddings similarity"""
        try:
            # Get embedding for user text
            user_embedding = await self.llm_client.embed([user_text])
            user_vector = user_embedding[0]
            
            # Convert to numpy array then to pgvector literal string '[v1, v2, ...]'
            user_vector_np = np.array(user_vector, dtype=np.float32)
            user_vector_str = '[' + ','.join(str(float(x)) for x in user_vector_np.tolist()) + ']'
            
            # Query database for similar tools using pgvector
            with psycopg2.connect(dsn=self.settings.database_url) as conn:
                # Register pgvector adapter for psycopg2 (optional for reads)
                register_vector(conn)
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    # Use pgvector similarity search
                    cur.execute("""
                        SELECT name, 
                               1 - (embedding <=> %s::vector) as similarity
                        FROM tool_embedding
                        WHERE 1 - (embedding <=> %s::vector) > %s
                        ORDER BY embedding <=> %s::vector
                        LIMIT %s
                    """, (user_vector_str, user_vector_str, self.similarity_threshold, user_vector_str, top_k))
                    
                    results = cur.fetchall()
                    
                    if not results:
                        # Fallback: return basic tools if no good matches
                        return ["get_today_shift_status", "whois"]
                    
                    # Return tools above threshold
                    selected_tools = []
                    for row in results:
                        if row['similarity'] >= self.similarity_threshold:
                            selected_tools.append(row['name'])
                    
                    return selected_tools[:top_k]
                    
        except Exception as e:
            print(f"Tool routing error: {e}")
            # Fallback to basic tools
            return ["get_today_shift_status", "whois"]
    
    async def embed_all_tools(self) -> None:
        """Embed all tools in the registry and store in database"""
        try:
            from llm.tools import TOOL_DESCRIPTIONS, TOOL_EXAMPLES
            
            # Prepare texts for embedding (description + examples)
            tool_texts = []
            tool_names = []
            
            for name, description in TOOL_DESCRIPTIONS.items():
                # Combine description with examples for better embedding
                examples = TOOL_EXAMPLES.get(name, [])
                combined_text = f"{description} Examples: {' '.join(examples[:3])}"  # Use first 3 examples
                
                tool_texts.append(combined_text)
                tool_names.append(name)
            
            # Get embeddings
            embeddings = await self.llm_client.embed(tool_texts)
            
            # Store in database
            with psycopg2.connect(dsn=self.settings.database_url) as conn:
                # Register pgvector adapter for psycopg2 (optional for reads)
                register_vector(conn)
                with conn.cursor() as cur:
                    # Clear existing embeddings
                    cur.execute("DELETE FROM tool_embedding")
                    
                    # Insert new embeddings
                    for name, embedding in zip(tool_names, embeddings):
                        embedding_np = np.array(embedding, dtype=np.float32)
                        embedding_str = '[' + ','.join(str(float(x)) for x in embedding_np.tolist()) + ']'
                        cur.execute("""
                            INSERT INTO tool_embedding (name, embedding)
                            VALUES (%s, %s::vector)
                            ON CONFLICT (name) DO UPDATE SET embedding = EXCLUDED.embedding
                        """, (name, embedding_str))
                    
                    conn.commit()
                    
        except Exception as e:
            raise Exception(f"Failed to embed tools: {str(e)}")
    
    async def add_tool_embedding(self, tool_name: str, description: str, examples: List[str] = None) -> None:
        """Add embedding for a single tool"""
        try:
            # Prepare text for embedding
            combined_text = description
            if examples:
                combined_text += f" Examples: {' '.join(examples[:3])}"
            
            # Get embedding
            embedding = await self.llm_client.embed([combined_text])
            embedding_np = np.array(embedding[0], dtype=np.float32)
            embedding_str = '[' + ','.join(str(float(x)) for x in embedding_np.tolist()) + ']'
            
            # Store in database
            with psycopg2.connect(dsn=self.settings.database_url) as conn:
                # Register pgvector adapter for psycopg2 (optional for reads)
                register_vector(conn)
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO tool_embedding (name, embedding)
                        VALUES (%s, %s::vector)
                        ON CONFLICT (name) DO UPDATE SET embedding = EXCLUDED.embedding
                    """, (tool_name, embedding_str))
                    
                    conn.commit()
                    
        except Exception as e:
            raise Exception(f"Failed to add tool embedding: {str(e)}")
    
    def get_tool_similarity_threshold(self) -> float:
        """Get current similarity threshold"""
        return self.similarity_threshold
    
    def set_tool_similarity_threshold(self, threshold: float) -> None:
        """Set similarity threshold for tool selection"""
        self.similarity_threshold = max(0.0, min(1.0, threshold))
