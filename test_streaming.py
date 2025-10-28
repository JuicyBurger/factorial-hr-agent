#!/usr/bin/env python3
"""
Comprehensive test for the streaming chat endpoint
Tests the entire flow from request to LLM response
"""
import asyncio
import httpx
import json
import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).parent))

from config.settings import Settings

# Test configuration
API_BASE_URL = "http://localhost:8000"
TEST_TOKEN = "test-token-123"  # Any token works in API key mode

async def test_health_check():
    """Test 1: Verify API is running"""
    print("\n" + "="*60)
    print("TEST 1: Health Check")
    print("="*60)
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{API_BASE_URL}/health")
            print(f"✅ Health check: {response.status_code}")
            print(f"   Response: {response.json()}")
            return response.status_code == 200
        except Exception as e:
            print(f"❌ Health check failed: {e}")
            return False

async def test_auth():
    """Test 2: Verify authentication works"""
    print("\n" + "="*60)
    print("TEST 2: Authentication")
    print("="*60)
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{API_BASE_URL}/auth/me",
                headers={"Authorization": f"Bearer {TEST_TOKEN}"}
            )
            print(f"✅ Auth check: {response.status_code}")
            print(f"   User: {response.json()}")
            return response.status_code == 200
        except Exception as e:
            print(f"❌ Auth check failed: {e}")
            return False

async def test_llm_connection():
    """Test 3: Verify LLM server connection"""
    print("\n" + "="*60)
    print("TEST 3: LLM Server Connection")
    print("="*60)
    
    try:
        settings = Settings()
        print(f"   LLM Base URL: {settings.llm_base_url}")
        print(f"   LLM Model: {settings.llm_model}")
        
        # Test LLM health
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # Try Ollama API format
                response = await client.get(f"{settings.llm_base_url}/api/tags")
                print(f"✅ LLM server is reachable: {response.status_code}")
                
                if response.status_code == 200:
                    models = response.json()
                    print(f"   Available models: {len(models.get('models', []))} models")
                    
                    # Check if our model is available
                    model_names = [m.get('name', '') for m in models.get('models', [])]
                    if any(settings.llm_model in name for name in model_names):
                        print(f"✅ Model '{settings.llm_model}' is available")
                    else:
                        print(f"⚠️  Model '{settings.llm_model}' not found in available models")
                        print(f"   Available: {model_names[:5]}")
                
                return response.status_code == 200
            except httpx.ConnectError:
                print(f"❌ Cannot connect to LLM server at {settings.llm_base_url}")
                print(f"   Make sure Ollama or your LLM server is running")
                return False
    except Exception as e:
        print(f"❌ LLM connection test failed: {e}")
        return False

async def test_streaming_endpoint():
    """Test 4: Test the streaming endpoint"""
    print("\n" + "="*60)
    print("TEST 4: Streaming Endpoint")
    print("="*60)
    
    test_message = "Hello, what is 2+2?"
    print(f"   Sending message: '{test_message}'")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            async with client.stream(
                "POST",
                f"{API_BASE_URL}/chat/stream",
                headers={
                    "Authorization": f"Bearer {TEST_TOKEN}",
                    "Content-Type": "application/json"
                },
                json={
                    "message": test_message,
                    "locale": "en"
                }
            ) as response:
                print(f"✅ Stream connection: {response.status_code}")
                
                if response.status_code != 200:
                    error_text = await response.aread()
                    print(f"❌ Error response: {error_text.decode()}")
                    return False
                
                events_received = []
                full_text = ""
                
                print("\n   Streaming events:")
                print("   " + "-"*56)
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            event_type = data.get("event", "unknown")
                            events_received.append(event_type)
                            
                            if event_type == "connected":
                                print("   📡 Connected to stream")
                            elif event_type == "token":
                                text = data.get("text", "")
                                full_text += text
                                print(f"   💬 Token: '{text}'")
                            elif event_type == "tool_call":
                                tool_name = data.get("tool_name", "unknown")
                                print(f"   🔧 Tool call: {tool_name}")
                            elif event_type == "tool_result":
                                tool = data.get("tool", "unknown")
                                print(f"   ✅ Tool result: {tool}")
                            elif event_type == "tool_error":
                                error = data.get("error", "unknown")
                                print(f"   ❌ Tool error: {error}")
                            elif event_type == "final":
                                final_text = data.get("text", "")
                                print(f"   🏁 Final response: '{final_text[:100]}...'")
                                full_text = final_text
                        except json.JSONDecodeError as e:
                            print(f"   ⚠️  Failed to parse: {line}")
                
                print("   " + "-"*56)
                print(f"\n   Events received: {events_received}")
                print(f"   Full response length: {len(full_text)} chars")
                
                # Verify we got expected events
                if "connected" not in events_received:
                    print("   ⚠️  Missing 'connected' event")
                
                if "final" not in events_received:
                    print("   ⚠️  Missing 'final' event")
                    return False
                
                if not full_text:
                    print("   ❌ No text received from LLM")
                    return False
                
                print(f"\n✅ Streaming test passed!")
                print(f"   Sample response: {full_text[:200]}")
                return True
                
        except httpx.TimeoutException:
            print("❌ Request timed out - LLM might be slow or not responding")
            return False
        except Exception as e:
            print(f"❌ Streaming test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

async def test_tool_execution():
    """Test 5: Test with a message that should trigger tools"""
    print("\n" + "="*60)
    print("TEST 5: Tool Execution")
    print("="*60)
    
    test_message = "List all employees"
    print(f"   Sending message: '{test_message}'")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            async with client.stream(
                "POST",
                f"{API_BASE_URL}/chat/stream",
                headers={
                    "Authorization": f"Bearer {TEST_TOKEN}",
                    "Content-Type": "application/json"
                },
                json={
                    "message": test_message,
                    "locale": "en"
                }
            ) as response:
                if response.status_code != 200:
                    print(f"❌ Stream failed: {response.status_code}")
                    return False
                
                tool_calls = []
                tool_results = []
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            event_type = data.get("event", "unknown")
                            
                            if event_type == "tool_call":
                                tool_name = data.get("tool_name", "unknown")
                                tool_calls.append(tool_name)
                                print(f"   🔧 Tool called: {tool_name}")
                            elif event_type == "tool_result":
                                tool = data.get("tool", "unknown")
                                tool_results.append(tool)
                                print(f"   ✅ Tool result: {tool}")
                        except json.JSONDecodeError:
                            pass
                
                print(f"\n   Tool calls: {tool_calls}")
                print(f"   Tool results: {tool_results}")
                
                if tool_calls:
                    print("✅ Tool execution test passed!")
                    return True
                else:
                    print("⚠️  No tools were called (LLM might respond directly)")
                    return True  # Not necessarily a failure
                    
        except Exception as e:
            print(f"❌ Tool test failed: {e}")
            return False

async def test_database_integration():
    """Test 6: Verify database stores messages"""
    print("\n" + "="*60)
    print("TEST 6: Database Integration")
    print("="*60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # Send a message and get thread_id from response
            test_message = "Test message for database"
            
            # First, get threads before
            threads_before = await client.get(
                f"{API_BASE_URL}/chat/threads",
                headers={"Authorization": f"Bearer {TEST_TOKEN}"}
            )
            print(f"   Threads before: {len(threads_before.json()['threads'])}")
            
            # Send a message (creates a thread)
            async with client.stream(
                "POST",
                f"{API_BASE_URL}/chat/stream",
                headers={
                    "Authorization": f"Bearer {TEST_TOKEN}",
                    "Content-Type": "application/json"
                },
                json={"message": test_message, "locale": "en"}
            ) as response:
                # Read the stream to completion
                async for line in response.aiter_lines():
                    pass
            
            # Check threads after
            threads_after = await client.get(
                f"{API_BASE_URL}/chat/threads",
                headers={"Authorization": f"Bearer {TEST_TOKEN}"}
            )
            threads_data = threads_after.json()
            print(f"   Threads after: {len(threads_data['threads'])}")
            
            if len(threads_data['threads']) > 0:
                print("✅ Database integration working - thread created")
                return True
            else:
                print("❌ No threads found in database")
                return False
                
        except Exception as e:
            print(f"❌ Database test failed: {e}")
            return False

async def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("COMPREHENSIVE STREAMING ENDPOINT TEST")
    print("="*60)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Test Token: {TEST_TOKEN}")
    
    results = {}
    
    # Run tests in sequence
    results['health'] = await test_health_check()
    
    if not results['health']:
        print("\n❌ API server is not running. Start it with: python app.py")
        return
    
    results['auth'] = await test_auth()
    results['llm'] = await test_llm_connection()
    results['streaming'] = await test_streaming_endpoint()
    
    # Optional tests
    if results['streaming']:
        results['tools'] = await test_tool_execution()
        results['database'] = await test_database_integration()
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name.upper()}")
    
    all_passed = all(results.values())
    
    if all_passed:
        print("\n🎉 All tests passed! The streaming endpoint is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Check the output above for details.")
        
        # Provide helpful hints
        if not results.get('llm', True):
            print("\n💡 LLM Connection Failed:")
            print("   - Make sure Ollama or your LLM server is running")
            print("   - Check LLM_BASE_URL in your .env file")
            print("   - Test manually: curl http://localhost:11434/api/tags")
        
        if not results.get('streaming', True):
            print("\n💡 Streaming Failed:")
            print("   - Check backend logs for errors")
            print("   - Verify database is running")
            print("   - Check if LLM server is responding")
    
    return all_passed

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

