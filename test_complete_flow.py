#!/usr/bin/env python3
"""
Test complete flow: Frontend -> Backend -> LLM -> Tool -> Factorial API
"""
import asyncio
import httpx
import json

API_URL = "http://localhost:8000/chat/stream"
TOKEN = "test-token-123"

async def test_employee_list():
    """Test listing employees through chat"""
    print("=" * 70)
    print("COMPLETE FLOW TEST: List Employees")
    print("=" * 70)
    print("\nSending: 'List all employees'\n")
    print("-" * 70)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream(
            "POST",
            API_URL,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json"
            },
            json={
                "message": "List all employees",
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
                    data = json.loads(line[6:])
                    event = data.get("event")
                    events.append(event)
                    
                    if event == "connected":
                        print("📡 Stream connected")
                    
                    elif event == "token":
                        text = data.get("text", "")
                        tokens.append(text)
                        print(f"💬 {text}", end="", flush=True)
                    
                    elif event == "tool_call":
                        tool_name = data.get("tool_name")
                        tool_args = data.get("tool_args")
                        tool_calls.append({"name": tool_name, "args": tool_args})
                        print(f"\n\n🔧 Tool call: {tool_name}")
                        print(f"   Args: {json.dumps(tool_args, indent=2)}")
                    
                    elif event == "tool_result":
                        tool = data.get("tool")
                        result = data.get("result")
                        tool_results.append({"tool": tool, "result": result})
                        print(f"\n✅ Tool result from {tool}:")
                        if result.get("success"):
                            print(f"   {result.get('message', 'Success')}")
                            if result.get("data"):
                                employees = result["data"]
                                if isinstance(employees, list):
                                    print(f"   Found {len(employees)} employees")
                        else:
                            print(f"   ❌ Error: {result.get('error', 'Unknown error')}")
                    
                    elif event == "tool_error":
                        error = data.get("error")
                        print(f"\n❌ Tool error: {error}")
                    
                    elif event == "final":
                        final_response = data.get("text", "")
                        print(f"\n\n🏁 Final response:")
                        print("-" * 70)
                        print(final_response)
                        print("-" * 70)
            
            # Summary
            print(f"\n{'='*70}")
            print("SUMMARY")
            print("=" * 70)
            print(f"Total events: {len(events)}")
            print(f"Tokens streamed: {len(tokens)}")
            print(f"Tool calls: {len(tool_calls)}")
            print(f"Tool results: {len(tool_results)}")
            
            # Verification
            print(f"\n{'='*70}")
            print("VERIFICATION")
            print("=" * 70)
            
            checks = {
                "Stream connected": "connected" in events,
                "LLM responded": len(tokens) > 0 or len(tool_calls) > 0,
                "Tool was called": len(tool_calls) > 0,
                "Tool executed successfully": any(r.get("result", {}).get("success") for r in tool_results),
                "Final response received": len(final_response) > 0,
            }
            
            for check, passed in checks.items():
                status = "✅" if passed else "❌"
                print(f"{status} {check}")
            
            all_passed = all(checks.values())
            
            if all_passed:
                print(f"\n🎉 ALL CHECKS PASSED!")
                print("Frontend -> Backend -> LLM -> Tool -> Factorial API flow is working!")
            else:
                print(f"\n⚠️  Some checks failed")
            
            return all_passed

if __name__ == "__main__":
    try:
        asyncio.run(test_employee_list())
    except KeyboardInterrupt:
        print("\n\nInterrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

