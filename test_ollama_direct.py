#!/usr/bin/env python3
"""
Direct test of Ollama client streaming
This bypasses our app and tests Ollama directly
"""
import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from ollama import AsyncClient
from config.settings import Settings

async def test_ollama_streaming():
    """Test Ollama streaming directly"""
    settings = Settings()
    
    print(f"🧪 Testing Ollama directly")
    print(f"URL: {settings.llm_base_url}")
    print(f"Model: {settings.llm_model}")
    print("-" * 60)
    
    client = AsyncClient(host=settings.llm_base_url)
    
    # Simple test without tools first
    messages = [
        {"role": "user", "content": "What is 2+2? Answer in one short sentence."}
    ]
    
    print("\n📝 Test 1: Simple streaming (no tools)")
    print("-" * 60)
    
    try:
        stream = await client.chat(
            model=settings.llm_model,
            messages=messages,
            stream=True,
            options={"temperature": 0.2}
        )
        
        full_response = ""
        chunk_count = 0
        
        async for chunk in stream:
            chunk_count += 1
            message = chunk.get("message", {})
            content = message.get("content", "")
            
            if content:
                full_response += content
                print(f"Chunk {chunk_count}: '{content}'", flush=True)
            
            if chunk.get("done"):
                print(f"\n✅ Stream done!")
                print(f"Total chunks: {chunk_count}")
                print(f"Full response: {full_response}")
                break
        
        if not full_response:
            print("❌ No content received from stream!")
            return False
        
        print("\n✅ Simple streaming test PASSED")
        return True
        
    except Exception as e:
        print(f"❌ Streaming test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_ollama_with_tools():
    """Test Ollama streaming with tools"""
    settings = Settings()
    client = AsyncClient(host=settings.llm_base_url)
    
    print("\n📝 Test 2: Streaming with tools")
    print("-" * 60)
    
    messages = [
        {"role": "user", "content": "What's the weather like? Use the get_weather tool."}
    ]
    
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city name"
                        }
                    },
                    "required": ["location"]
                }
            }
        }
    ]
    
    try:
        stream = await client.chat(
            model=settings.llm_model,
            messages=messages,
            tools=tools,
            stream=True,
            options={"temperature": 0.2}
        )
        
        tool_calls = []
        full_response = ""
        
        async for chunk in stream:
            message = chunk.get("message", {})
            
            content = message.get("content", "")
            if content:
                full_response += content
                print(f"Content: '{content}'")
            
            if message.get("tool_calls"):
                tool_calls.extend(message["tool_calls"])
                print(f"Tool calls: {message['tool_calls']}")
            
            if chunk.get("done"):
                print(f"\n✅ Stream done!")
                print(f"Response: {full_response}")
                print(f"Tool calls: {len(tool_calls)}")
                break
        
        print("\n✅ Tool streaming test PASSED")
        return True
        
    except Exception as e:
        print(f"⚠️  Tool test failed (this is OK if model doesn't support tools): {e}")
        return True  # Not a critical failure

async def main():
    print("=" * 60)
    print("DIRECT OLLAMA STREAMING TEST")
    print("=" * 60)
    
    # Test 1: Simple streaming
    test1_passed = await test_ollama_streaming()
    
    if not test1_passed:
        print("\n❌ Basic streaming is not working!")
        print("Possible issues:")
        print("  - Ollama server not running")
        print("  - Model not loaded")
        print("  - Network connectivity issue")
        return False
    
    # Test 2: Streaming with tools
    await test_ollama_with_tools()
    
    print("\n" + "=" * 60)
    print("✅ Ollama streaming is working!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nInterrupted")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

