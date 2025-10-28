#!/usr/bin/env python3
"""
Frontend-Backend Integration Test
Comprehensive test that simulates exactly what the frontend does
"""
import asyncio
import httpx
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

API_BASE_URL = "http://localhost:8000"
TEST_TOKEN = "test-token-123"

async def test_complete_flow():
    """Test complete FE-BE streaming flow"""
    print("\n" + "="*70)
    print("FRONTEND-BACKEND INTEGRATION TEST")
    print("="*70)
    
    test_message = "Who are you?"
    print(f"\n📝 Test Message: '{test_message}'")
    print("-" * 70)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # Step 1: FE makes POST request
            print("\n[1] Frontend: Making POST request to /chat/stream...")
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
                # Step 2: Check response status
                print(f"[2] Backend: Response status = {response.status_code}")
                
                if response.status_code != 200:
                    error_text = await response.aread()
                    print(f"    ❌ Error: {error_text.decode()}")
                    return False
                
                # Step 3: FE starts listening to stream
                print(f"[3] Frontend: Listening to event stream...")
                print("-" * 70)
                
                events = []
                tokens_received = []
                final_text = ""
                connected = False
                stream_ended_gracefully = False
                
                # Step 4: Process each event
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            event_type = data.get("event", "unknown")
                            events.append(event_type)
                            
                            if event_type == "connected":
                                connected = True
                                print("    ✅ Stream connected")
                            
                            elif event_type == "token":
                                text = data.get("text", "")
                                tokens_received.append(text)
                                print(f"    💬 Token: '{text}'", end="", flush=True)
                            
                            elif event_type == "tool_call":
                                tool_name = data.get("tool_name", "unknown")
                                print(f"\n    🔧 Tool call: {tool_name}")
                            
                            elif event_type == "tool_result":
                                tool = data.get("tool", "unknown")
                                print(f"\n    ✅ Tool result: {tool}")
                            
                            elif event_type == "tool_error":
                                error = data.get("error", "unknown")
                                print(f"\n    ❌ Tool error: {error}")
                            
                            elif event_type == "final":
                                final_text = data.get("text", "")
                                stream_ended_gracefully = True
                                print(f"\n    🏁 Final response received")
                            
                            elif event_type == "error":
                                error = data.get("error", "unknown")
                                print(f"\n    ❌ Error: {error}")
                        
                        except json.JSONDecodeError as e:
                            print(f"\n    ⚠️  Failed to parse SSE: {line}")
                
                print("\n" + "-" * 70)
                
                # Step 5: Verify results
                print("\n[5] Frontend: Processing complete")
                print(f"    Events received: {len(events)}")
                print(f"    Tokens received: {len(tokens_received)}")
                print(f"    Full response length: {len(final_text)} chars")
                
                # Check 1: FE can call API correctly
                check1 = response.status_code == 200
                print(f"\n✓ CHECK 1: FE can call API correctly: {'✅ PASS' if check1 else '❌ FAIL'}")
                
                # Check 2: BE initiates streaming correctly
                check2 = connected
                print(f"✓ CHECK 2: BE initiates streaming correctly: {'✅ PASS' if check2 else '❌ FAIL'}")
                
                # Check 3: FE receives and processes tokens
                check3 = len(tokens_received) > 0
                print(f"✓ CHECK 3: FE receives tokens: {'✅ PASS' if check3 else '❌ FAIL'}")
                print(f"           Received {len(tokens_received)} tokens")
                
                # Check 4: Stream ends gracefully
                check4 = stream_ended_gracefully
                print(f"✓ CHECK 4: Stream ends gracefully: {'✅ PASS' if check4 else '❌ FAIL'}")
                
                # Check 5: FE can display complete response
                check5 = len(final_text) > 0
                print(f"✓ CHECK 5: FE has complete response: {'✅ PASS' if check5 else '❌ FAIL'}")
                
                # Display the final response
                if final_text:
                    print(f"\n📄 FINAL RESPONSE TO DISPLAY:")
                    print("-" * 70)
                    print(final_text)
                    print("-" * 70)
                
                # Overall result
                all_passed = all([check1, check2, check3, check4, check5])
                
                print(f"\n{'='*70}")
                if all_passed:
                    print("🎉 ALL CHECKS PASSED!")
                    print("Frontend-Backend integration is working correctly!")
                else:
                    print("⚠️  SOME CHECKS FAILED")
                    print("Review the results above for details.")
                print("="*70)
                
                return all_passed
                
        except httpx.TimeoutException:
            print("❌ Request timed out")
            return False
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

async def test_multiple_messages():
    """Test multiple consecutive messages"""
    print("\n" + "="*70)
    print("TESTING MULTIPLE CONSECUTIVE MESSAGES")
    print("="*70)
    
    messages_to_test = [
        "Hello!",
        "What can you help me with?",
        "Tell me about attendance tracking"
    ]
    
    for i, msg in enumerate(messages_to_test, 1):
        print(f"\n[Message {i}/{len(messages_to_test)}]: '{msg}'")
        print("-" * 70)
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                async with client.stream(
                    "POST",
                    f"{API_BASE_URL}/chat/stream",
                    headers={
                        "Authorization": f"Bearer {TEST_TOKEN}",
                        "Content-Type": "application/json"
                    },
                    json={"message": msg, "locale": "en"}
                ) as response:
                    if response.status_code != 200:
                        print(f"❌ Failed with status {response.status_code}")
                        return False
                    
                    has_final = False
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = json.loads(line[6:])
                            if data.get("event") == "final":
                                has_final = True
                                final_text = data.get("text", "")
                                print(f"✅ Response: {final_text[:100]}...")
                    
                    if not has_final:
                        print("❌ No final response received")
                        return False
                    
            except Exception as e:
                print(f"❌ Error: {e}")
                return False
        
        # Small delay between messages
        await asyncio.sleep(0.5)
    
    print("\n✅ All messages processed successfully!")
    return True

async def main():
    """Run all integration tests"""
    
    # Test 1: Complete flow
    test1_passed = await test_complete_flow()
    
    if not test1_passed:
        print("\n⚠️  Basic integration test failed. Fix this before continuing.")
        return False
    
    # Test 2: Multiple messages
    print("\n")
    test2_passed = await test_multiple_messages()
    
    return test1_passed and test2_passed

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

