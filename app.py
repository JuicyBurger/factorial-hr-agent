"""
FastAPI Backend for Factorial HR Chat Interface
Main application entry point with streaming chat endpoint
"""
import os
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, AsyncGenerator, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import httpx

from auth.oauth import get_current_user, oauth_router
from llm.client import LLMClient
from llm.router import ToolRouter
from llm.tools import TOOL_SCHEMAS
from tools.executors import ToolExecutor
from db.models import ChatMessage, ToolCall, get_db_connection
from db.repo import ChatRepository
from config.settings import Settings

# Initialize settings
settings = Settings()

# Rate limiter
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Factorial HR Chat API",
    description="AI-powered chat interface for Factorial HR platform",
    version="1.0.0"
)

# Add rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d{2,5})?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "PUT", "OPTIONS"],
    allow_headers=["*"] ,
    expose_headers=["*"]  # Allow frontend to read all response headers (needed for SSE)
)

# Initialize clients
llm_client = LLMClient(settings.llm_base_url, settings.llm_model, settings.embedding_model)
tool_router = ToolRouter(llm_client, settings.tool_similarity_threshold)
tool_executor = ToolExecutor(
    settings.factorial_api_base,
    use_api_key=settings.use_api_key_auth,
    api_key=settings.factorial_api_key
)
chat_repo = ChatRepository()

# Include OAuth routes
app.include_router(oauth_router, prefix="/auth", tags=["authentication"])

security = HTTPBearer()

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/health")
async def health_check():
    """Detailed health check"""
    try:
        # Test LLM connection
        await llm_client.health_check()
        
        # Test database connection
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        
        return {
            "status": "healthy",
            "llm": "connected",
            "database": "connected",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")

def sse_event(data: Dict[str, Any]) -> str:
    """Helper to format SSE events consistently"""
    return "data: " + json.dumps(data) + "\n\n"

@app.post("/chat/stream")
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def chat_stream(
    request: Request,
    payload: Dict,
    current_user: dict = Depends(get_current_user)
):
    """
    Streaming chat endpoint with tool execution
    Returns Server-Sent Events (SSE) for real-time responses
    """
    user_message = payload.get("message", "").strip()
    thread_id = payload.get("thread_id")
    locale = payload.get("locale", "en")
    
    if not user_message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    
    # Create or get thread
    if not thread_id:
        thread_id = await chat_repo.create_thread(current_user["id"])
    
    # Store user message
    await chat_repo.save_message(thread_id, "user", {"text": user_message})
    
    # Set thread title from first user message (only if not already set)
    await chat_repo.ensure_thread_title(thread_id, user_message[:80])
    
    async def generate_response():
        try:
            # Send initial connection confirmation with thread_id
            yield sse_event({"event": "connected", "thread_id": thread_id})
            
            # 1. Tool selection using embeddings router
            # Temporarily bypass tool router for debugging
            selected_tools = list(TOOL_SCHEMAS.keys())
            print(f"[DEBUG] Using all {len(selected_tools)} tools: {selected_tools}")
            
            # try:
            #     selected_tools = await tool_router.shortlist_tools(
            #         user_message, 
            #         top_k=6,
            #         user_id=current_user["id"]
            #     )
            # except Exception as e:
            #     # If tool router fails (e.g., LLM not available), use all tools
            #     print(f"Tool router failed: {e}. Using all available tools.")
            #     selected_tools = list(TOOL_SCHEMAS.keys())
            
            if not selected_tools:
                yield sse_event({"event": "final", "text": "I need more information to help you. Could you please be more specific?"})
                return
            
            # 2. Prepare tools for LLM
            tools = [TOOL_SCHEMAS[name] for name in selected_tools if name in TOOL_SCHEMAS]
            
            # 3. System prompt with localization and validation rules
            system_prompt = f"""You are a helpful HR assistant for Factorial. 
            You can help with employee management and attendance tracking.
            Always respond in {locale} language.
            
            Tool Usage Rules:
            1. NEVER put names or emails in ID fields. IDs are always numeric.
            2. If you don't know an employee's ID, use the 'search' parameter or call list_employees first.
            3. Chain tools when needed: e.g., to get Dave's details, first search for Dave to get his ID, then get details.
            4. If multiple matches are found, ask the user to specify which one by showing the options.
            5. Always validate that required parameters are present before calling tools.
            6. Prefer the shortest tool chain that achieves the user's goal.
            7. For clock in/out: NEVER include clock_time parameter unless user explicitly specifies a time. Omit it to use current time.
            8. The toggle_clock tool automatically handles both clock-in and clock-out - just call it and it determines the action.
            
            When responding:
            - Be concise and friendly
            - Format responses clearly with proper structure
            - If asking for clarification, be specific about what you need
            - Never expose internal tool names, implementation details, or return JSON-like strings unless explicitly requested
            - If an action requires an employee ID (e.g., clock in/out), resolve it first using the person's name or email, then perform the action"""
            
            # 4. Build conversation history from database (last 12 messages to control prompt size)
            history = await chat_repo.get_thread_messages(thread_id, current_user["id"])
            history_msgs = []
            for row in history[-12:]:
                content_data = row.get("content") or {}
                text = content_data.get("text", "")
                if text and row["role"] in ("user", "assistant", "system"):
                    history_msgs.append({"role": row["role"], "content": text})
            
            # Initialize conversation with system prompt + history
            messages = [{"role": "system", "content": system_prompt}, *history_msgs]
            
            # Track tool calls for safety
            tool_call_count = 0
            max_tool_calls = settings.max_tools_per_turn
            
            # Model-driven chaining loop
            while tool_call_count < max_tool_calls:
                print(f"[APP] LLM call #{tool_call_count + 1}, messages: {len(messages)}")
                
                # Stream LLM response for this iteration
                accumulated_text = ""
                tool_was_called = False
                
                async for chunk in llm_client.stream_chat(messages, tools=tools):
                    if chunk.get("event") == "token":
                        # Accumulate text for final message
                        accumulated_text += chunk.get("text", "")
                        yield sse_event(chunk)
                    elif chunk.get("event") == "tool_call":
                        tool_was_called = True
                        tool_call_count += 1
                        
                        # Execute tool
                        tool_name = chunk["tool_name"]
                        tool_args = chunk["tool_args"]
                        
                        # Store tool call
                        call_id = str(uuid.uuid4())
                        await chat_repo.save_tool_call(
                            thread_id, call_id, tool_name, tool_args, "pending"
                        )
                        
                        # Stream tool call event
                        yield sse_event({
                            "event": "tool_call",
                            "tool": tool_name,
                            "args": tool_args,
                            "call_number": tool_call_count
                        })
                        
                        try:
                            # Execute tool
                            result = await tool_executor.execute_tool(
                                tool_name, tool_args, current_user["id"]
                            )
                            
                            # Store successful result
                            await chat_repo.update_tool_call(
                                call_id, "success", result, None
                            )
                            
                            # Stream tool result
                            yield sse_event({
                                "event": "tool_result", 
                                "tool": tool_name, 
                                "success": result.get("success", False),
                                "message": result.get("message", ""),
                                "has_data": bool(result.get("data"))
                            })
                            
                            # Append tool result to conversation for chaining
                            tool_result_content = {
                                "tool_name": tool_name,
                                "success": result.get("success", False),
                                "result": result
                            }
                            
                            # Add assistant message about calling the tool
                            messages.append({
                                "role": "assistant",
                                "content": f"I'll call the {tool_name} tool with the specified parameters."
                            })
                            
                            # Add tool result as user message (simulating tool response)
                            messages.append({
                                "role": "user",
                                "content": f"Tool '{tool_name}' returned: {json.dumps(tool_result_content)}"
                            })
                            
                            # If tool succeeded with data, immediately run a formatting pass and finalize
                            if result.get("success") and result.get("data"):
                                print(f"[APP] Immediate formatting pass for successful tool: {tool_name}")
                                format_messages = [
                                    {"role": "system", "content": f"You are a helpful HR assistant. Format the tool result into a natural, concise response in {locale}. Do not propose unrelated next actions."},
                                    {"role": "user", "content": user_message},
                                    {"role": "assistant", "content": f"I used the {tool_name} tool."},
                                    {"role": "user", "content": json.dumps(result.get("data"))}
                                ]
                                formatted_text = ""
                                async for fmt in llm_client.stream_chat(format_messages, tools=None):
                                    if fmt.get("event") == "token":
                                        formatted_text += fmt.get("text", "")
                                        yield sse_event(fmt)
                                    elif fmt.get("event") == "final":
                                        formatted_text = fmt.get("text", formatted_text)
                                        break
                                # Save and finalize
                                await chat_repo.save_message(
                                    thread_id, "assistant", {"text": formatted_text}
                                )
                                yield sse_event({"event": "final", "text": formatted_text})
                                return
                            elif result.get("success") and not result.get("data"):
                                # No data returned (e.g., empty search) → produce a friendly clarification without tool names
                                print("[APP] No data from tool; asking for clarification without exposing tools")
                                no_data_messages = [
                                    {"role": "system", "content": f"Respond in {locale}. Do not mention internal tools or implementation details. Explain briefly that nothing was found and ask for a minimal clarification (e.g., name or email). Never output JSON."},
                                    {"role": "user", "content": user_message},
                                    {"role": "assistant", "content": result.get("message", "")}
                                ]
                                friendly_text = ""
                                async for fmt in llm_client.stream_chat(no_data_messages, tools=None):
                                    if fmt.get("event") == "token":
                                        friendly_text += fmt.get("text", "")
                                        yield sse_event(fmt)
                                    elif fmt.get("event") == "final":
                                        friendly_text = fmt.get("text", friendly_text)
                                        break
                                await chat_repo.save_message(thread_id, "assistant", {"text": friendly_text})
                                yield sse_event({"event": "final", "text": friendly_text})
                                return
                            elif not result.get("success"):
                                # Tool failed or needs clarification; if multiple choices provided, compose a neutral question
                                needs = result.get("needs", {})
                                choices = result.get("data") if isinstance(result.get("data"), list) else []
                                if needs and choices:
                                    # Build a friendly clarification message without tool names
                                    lines = ["I found multiple matching employees. Please choose one by ID:"]
                                    for emp in choices[:10]:
                                        eid = emp.get("id")
                                        name = emp.get("full_name", "Unknown")
                                        email = emp.get("email", "")
                                        lines.append(f"- {eid}: {name}{(' — ' + email) if email else ''}")
                                    clarify_text = "\n".join(lines)
                                    await chat_repo.save_message(thread_id, "assistant", {"text": clarify_text})
                                    yield sse_event({"event": "final", "text": clarify_text})
                                    return
                                else:
                                    # Generic friendly fallback
                                    fallback_messages = [
                                        {"role": "system", "content": f"Respond in {locale}. Do not mention internal tools or implementation details. Apologize briefly and ask for the minimal info to proceed. Never output JSON."},
                                        {"role": "user", "content": user_message},
                                        {"role": "assistant", "content": result.get("message", "")}
                                    ]
                                    fallback_text = ""
                                    async for fmt in llm_client.stream_chat(fallback_messages, tools=None):
                                        if fmt.get("event") == "token":
                                            fallback_text += fmt.get("text", "")
                                            yield sse_event(fmt)
                                        elif fmt.get("event") == "final":
                                            fallback_text = fmt.get("text", fallback_text)
                                            break
                                    await chat_repo.save_message(thread_id, "assistant", {"text": fallback_text})
                                    yield sse_event({"event": "final", "text": fallback_text})
                                    return
                            
                        except Exception as e:
                            # Store error result
                            await chat_repo.update_tool_call(
                                call_id, "api_error", None, str(e)
                            )
                            
                            yield sse_event({
                                "event": "tool_error", 
                                "tool": tool_name, 
                                "error": str(e)
                            })
                            
                            # Friendly, non-technical error message
                            error_messages = [
                                {"role": "system", "content": f"Respond in {locale}. Do not mention internal tools or implementation details. Apologize briefly and ask for the minimal info to proceed. Never output JSON."},
                                {"role": "user", "content": user_message},
                                {"role": "assistant", "content": str(e)}
                            ]
                            friendly_error = ""
                            async for fmt in llm_client.stream_chat(error_messages, tools=None):
                                if fmt.get("event") == "token":
                                    friendly_error += fmt.get("text", "")
                                    yield sse_event(fmt)
                                elif fmt.get("event") == "final":
                                    friendly_error = fmt.get("text", friendly_error)
                                    break
                            await chat_repo.save_message(thread_id, "assistant", {"text": friendly_error})
                            yield sse_event({"event": "final", "text": friendly_error})
                            return
                    
                    elif chunk.get("event") == "final":
                        # Check if we should continue chaining
                        if tool_was_called:
                            # Tool was called, continue loop for LLM to process result
                            print(f"[APP] Tool was called, continuing chain...")
                            break  # Break inner loop, continue outer while loop
                        else:
                            # No tool called, we're done
                            final_text = accumulated_text if accumulated_text else chunk.get("text", "")
                            
                            # Store final assistant response
                            await chat_repo.save_message(
                                thread_id, "assistant", {"text": final_text}
                            )
                            
                            # Send final event and exit
                            yield sse_event({"event": "final", "text": final_text})
                            return  # Exit the entire function
                
                # End of inner async for loop
                
            # End of while loop - check if we hit the limit
            if tool_call_count >= max_tool_calls:
                safety_msg = f"I've reached the maximum number of tool calls ({max_tool_calls}). Please let me know if you need further assistance."
                yield sse_event({"event": "token", "text": safety_msg})
                yield sse_event({"event": "final", "text": safety_msg})
                await chat_repo.save_message(thread_id, "assistant", {"text": safety_msg})
                return
                
        except Exception as llm_error:
                # LLM failed - send helpful error message
                import traceback
                error_details = traceback.format_exc()
                print(f"[APP] LLM ERROR: {error_details}")
                error_msg = f"⚠️ LLM service is not available. Error: {str(llm_error)}\n\nPlease configure the LLM server in your backend/.env:\nLLM_BASE_URL=http://your-llm-server:11434"
                await chat_repo.save_message(thread_id, "assistant", {"text": error_msg})
                yield sse_event({"event": "final", "text": error_msg})
                return
            
        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"[APP] ERROR in generate_response: {error_details}")
            error_msg = f"An error occurred: {str(e)}"
            try:
                await chat_repo.save_message(thread_id, "assistant", {"text": error_msg})
            except Exception as db_err:
                print(f"[APP] Failed to save error message to DB: {db_err}")
            yield sse_event({"event": "final", "text": error_msg})
    
    return StreamingResponse(
        generate_response(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )

@app.get("/chat/threads")
async def get_threads(current_user: dict = Depends(get_current_user)):
    """Get user's chat threads"""
    threads = await chat_repo.get_user_threads(current_user["id"])
    return {"threads": threads}

@app.get("/chat/threads/{thread_id}/messages")
async def get_thread_messages(
    thread_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get messages for a specific thread"""
    rows = await chat_repo.get_thread_messages(thread_id, current_user["id"])
    
    # Transform DB rows to UI-shaped messages for UChatMessages component
    ui_messages = []
    for row in rows:
        content = row.get("content") or {}
        text = content.get("text", "")
        created = row.get("created_at")
        
        # Convert datetime to ISO string if needed
        if isinstance(created, datetime):
            created_str = created.isoformat()
        else:
            created_str = created
        
        ui_messages.append({
            "id": row["id"],
            "role": row["role"],
            "parts": [{"type": "text", "text": text}],
            "createdAt": created_str,
        })
    
    return {"messages": ui_messages}

@app.delete("/chat/threads/{thread_id}")
async def delete_thread(
    thread_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete a chat thread"""
    deleted = await chat_repo.delete_thread(thread_id, current_user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Thread not found or access denied")
    return {"success": True}

@app.post("/tools/embed")
async def embed_tools():
    """Admin endpoint to embed all tools in the registry"""
    try:
        await tool_router.embed_all_tools()
        return {"status": "success", "message": "All tools embedded successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to embed tools: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
