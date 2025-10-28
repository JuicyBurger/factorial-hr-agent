"""
LLM client using the official Ollama Python client.
Handles chat completions, streaming, and embeddings.
"""
import asyncio
import json
from typing import Any, AsyncGenerator, Dict, List, Optional

from config.settings import Settings

try:
    # Prefer official Ollama async client
    from ollama import AsyncClient as OllamaAsyncClient
except Exception:  # pragma: no cover
    OllamaAsyncClient = None  # type: ignore


class LLMClient:
    """Client for a remote Ollama server using the official Python client."""

    def __init__(self, base_url: str, model: str, embedding_model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.embedding_model = embedding_model
        if OllamaAsyncClient is None:
            raise RuntimeError(
                "The 'ollama' package is required. Please add 'ollama' to backend/requirements.txt and install."
            )
        self.client = OllamaAsyncClient(host=self.base_url)

    async def health_check(self) -> bool:
        """Ping the Ollama server to verify availability."""
        try:
            # List installed models as a simple health check
            await self.client.list()
            return True
        except Exception:
            return False

    async def embed(self, texts: List[str]) -> List[List[float]]:
        """Get embeddings using the Ollama embeddings API."""
        try:
            embeddings: List[List[float]] = []
            for text in texts:
                resp = await self.client.embeddings(model=self.embedding_model, prompt=text)
                # resp: { 'embedding': [...] }
                embeddings.append(resp["embedding"])  # type: ignore[index]
            return embeddings
        except Exception as e:  # pragma: no cover
            raise Exception(f"Embedding request failed: {str(e)}")

    async def chat(
        self, messages: List[Dict[str, str]], tools: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """Single chat completion."""
        try:
            kwargs: Dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "options": {"temperature": 0.2, "top_p": 0.9},
            }
            if tools:
                kwargs["tools"] = tools
                # Note: Ollama doesn't support tool_choice parameter

            resp = await self.client.chat(**kwargs)
            return resp  # type: ignore[return-value]
        except Exception as e:  # pragma: no cover
            raise Exception(f"Chat request failed: {str(e)}")

    async def stream_chat(
        self, messages: List[Dict[str, str]], tools: Optional[List[Dict]] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream chat completion with tool calling support."""
        accumulated_text = ""
        try:
            kwargs: Dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "options": {"temperature": 0.2, "top_p": 0.9},
            }
            if tools:
                kwargs["tools"] = tools
                # Note: Ollama doesn't support tool_choice parameter

            # Async generator of chunks
            stream = await self.client.chat(**kwargs)
            async for chunk in stream:  # each chunk is a dict
                try:
                    message = chunk.get("message", {})

                    # token event
                    content = message.get("content")
                    if content:
                        accumulated_text += content
                        yield {"event": "token", "text": content}

                    # tool calls
                    tool_calls = message.get("tool_calls")
                    if tool_calls:
                        for tool_call in tool_calls:
                            # 'arguments' may already be a dict depending on server
                            raw_args = tool_call.get("function", {}).get("arguments", "{}")
                            try:
                                args_obj = (
                                    raw_args
                                    if isinstance(raw_args, dict)
                                    else json.loads(raw_args or "{}")
                                )
                            except Exception:
                                args_obj = {}
                            yield {
                                "event": "tool_call",
                                "tool_name": tool_call.get("function", {}).get("name", ""),
                                "tool_args": args_obj,
                            }

                    # final event
                    if chunk.get("done"):
                        # Send final event with accumulated text
                        yield {"event": "final", "text": accumulated_text}
                        break
                except Exception as parse_err:
                    yield {"event": "error", "error": f"Stream parsing error: {parse_err}"}
                    break
            
            # If we exited the loop without a final event, send one
            if accumulated_text and not chunk.get("done"):
                yield {"event": "final", "text": accumulated_text}
                
        except Exception as e:  # pragma: no cover
            yield {"event": "error", "error": f"Stream request failed: {str(e)}"}

    async def close(self):  # pragma: no cover
        """Close the client if needed."""
        try:
            await self.client.close()
        except Exception:
            pass
