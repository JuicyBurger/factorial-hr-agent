#!/usr/bin/env python3
"""
Test model-driven chaining: "Give me Dave gunalan details"
Should chain: search for Dave → get ID → fetch details
"""
import asyncio
import httpx
import json
import time

API_URL = "http://localhost:8000/chat/stream"
TOKEN = "test-token-123"

async def test_chaining():
    """Test that asking for Dave's details triggers tool chaining"""
    print("=" * 70)
    print("CHAINING TEST: Get Dave gunalan details")
    print("=" * 70)
    print("\nExpected chain:")
    print("1. LLM realizes it needs Dave's ID")
    print("2. Calls list_employees or get_employee_details with search='Dave gunalan'")
    print("3. Gets Dave's ID from search results")
    print("4. Calls get_employee_details with the ID")
    print("5. Formats final response")
    print("-" * 70)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        start_time = time.time()
        
        async with client.stream(
            "POST",
            API_URL,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json"
            },
            json={
                "message": "Give me Dave gunalan details",
                "locale": "en"
            }
        ) as response:
            if response.status_code != 200:
                print(f"❌ Error: {response.status_code}")
                return
            
            print(f"✅ Connected (Status: {response.status_code})\n")
            
            events = []
            tokens = []
            tool_calls = []
            tool_results = []
            final_response = ""
            
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    try:
                        data = json.loads(line[6:])
                        event = data.get("event")
                        events.append(event)
                        
                        if event == "connected":
                            print("📡 Stream connected")
                        
                        elif event == "token":
                            text = data.get("text", "")
                            tokens.append(text)
                            print(f"{text}", end="", flush=True)
                        
                        elif event == "tool_call":
                            tool_name = data.get("tool")
                            tool_args = data.get("args")
                            call_number = data.get("call_number", 0)
                            tool_calls.append({
                                "name": tool_name, 
                                "args": tool_args,
                                "call_number": call_number
                            })
                            print(f"\n\n🔧 Tool Call #{call_number}: {tool_name}")
                            print(f"   Args: {json.dumps(tool_args, indent=2)}")
                        
                        elif event == "tool_result":
                            tool = data.get("tool")
                            success = data.get("success")
                            message = data.get("message", "")
                            tool_results.append({
                                "tool": tool, 
                                "success": success,
                                "message": message
                            })
                            status = "✅" if success else "❌"
                            print(f"\n{status} Tool Result: {tool}")
                            print(f"   {message[:100]}..." if len(message) > 100 else f"   {message}")
                        
                        elif event == "tool_error":
                            error = data.get("error")
                            print(f"\n❌ Tool error: {error}")
                        
                        elif event == "final":
                            final_response = data.get("text", "")
                            print(f"\n\n{'='*70}")
                            print("FINAL RESPONSE:")
                            print("=" * 70)
                            print(final_response)
                            print("=" * 70)
                    except json.JSONDecodeError:
                        print(f"Failed to parse: {line}")
            
            # Analysis
            elapsed = time.time() - start_time
            print(f"\n{'='*70}")
            print("CHAINING ANALYSIS")
            print("=" * 70)
            print(f"Total time: {elapsed:.2f}s")
            print(f"Total events: {len(events)}")
            print(f"Tokens streamed: {len(tokens)}")
            print(f"Tool calls: {len(tool_calls)}")
            
            # Check chaining behavior
            print(f"\nTool Chain:")
            for i, call in enumerate(tool_calls, 1):
                print(f"{i}. {call['name']} (call #{call['call_number']})")
                if 'search' in call['args']:
                    print(f"   → Searching for: {call['args']['search']}")
                elif 'employee_id' in call['args']:
                    print(f"   → Using ID: {call['args']['employee_id']}")
            
            # Verification
            print(f"\n{'='*70}")
            print("VERIFICATION")
            print("=" * 70)
            
            checks = {
                "Stream connected": "connected" in events,
                "Multiple tool calls": len(tool_calls) >= 2,
                "Search performed": any('search' in call.get('args', {}) or 'Dave' in str(call.get('args', {})) for call in tool_calls),
                "Details fetched": any('get_employee_details' in call['name'] for call in tool_calls),
                "Final response has details": "Dave" in final_response and ("email" in final_response.lower() or "@" in final_response),
            }
            
            for check, passed in checks.items():
                status = "✅" if passed else "❌"
                print(f"{status} {check}")
            
            all_passed = all(checks.values())
            
            if all_passed:
                print(f"\n🎉 CHAINING WORKS PERFECTLY!")
                print("The LLM successfully chained tools to get Dave's details!")
            else:
                print(f"\n⚠️  Some checks failed - chaining may need adjustment")
            
            return all_passed

async def test_clarification():
    """Test clarification when multiple matches found"""
    print("\n\n" + "=" * 70)
    print("CLARIFICATION TEST: Search for 'a' (should find multiple)")
    print("=" * 70)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream(
            "POST",
            API_URL,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json"
            },
            json={
                "message": "Show me details for employee with name containing 'a'",
                "locale": "en"
            }
        ) as response:
            if response.status_code != 200:
                print(f"❌ Error: {response.status_code}")
                return
            
            final_response = ""
            has_clarification = False
            
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    try:
                        data = json.loads(line[6:])
                        
                        if data.get("event") == "token":
                            print(data.get("text", ""), end="", flush=True)
                        
                        elif data.get("event") == "tool_result":
                            if not data.get("success") and "multiple" in data.get("message", "").lower():
                                has_clarification = True
                                print(f"\n\n✅ Clarification triggered: {data.get('message')}")
                        
                        elif data.get("event") == "final":
                            final_response = data.get("text", "")
                    except:
                        pass
            
            print(f"\n\n{'='*70}")
            print(f"Clarification requested: {'✅ YES' if has_clarification else '❌ NO'}")
            print("=" * 70)

if __name__ == "__main__":
    try:
        print("🚀 Starting chaining tests...\n")
        asyncio.run(test_chaining())
        asyncio.run(test_clarification())
    except KeyboardInterrupt:
        print("\n\nInterrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
