#!/usr/bin/env python3
"""
Test that LLM can intelligently use Factorial API parameters
"""
import asyncio
import httpx
import json

API_URL = "http://localhost:8000/chat/stream"
TOKEN = "test-token-123"

async def test_query(query: str, expected_params: list):
    """Test a single query and check if expected parameters are used"""
    print(f"\n{'='*70}")
    print(f"Query: {query}")
    print(f"Expected params: {', '.join(expected_params)}")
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
                "message": query,
                "locale": "en"
            }
        ) as response:
            if response.status_code != 200:
                print(f"❌ Error: {response.status_code}")
                return False
            
            tool_calls = []
            found_params = []
            
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    try:
                        data = json.loads(line[6:])
                        
                        if data.get("event") == "token":
                            print(data.get("text", ""), end="", flush=True)
                        
                        elif data.get("event") == "tool_call":
                            tool_name = data.get("tool")
                            tool_args = data.get("args", {})
                            tool_calls.append({"name": tool_name, "args": tool_args})
                            
                            print(f"\n\n🔧 Tool: {tool_name}")
                            print(f"   Args: {json.dumps(tool_args, indent=2)}")
                            
                            # Extract which parameters were used
                            for param in expected_params:
                                if param in tool_args and tool_args[param]:
                                    found_params.append(param)
                        
                        elif data.get("event") == "final":
                            break
                    except:
                        pass
            
            # Verification
            print(f"\n\n{'='*70}")
            print("VERIFICATION")
            print("=" * 70)
            print(f"Tool calls made: {len(tool_calls)}")
            print(f"Expected params: {expected_params}")
            print(f"Found params: {found_params}")
            
            success = any(param in found_params for param in expected_params)
            status = "✅ PASS" if success else "❌ FAIL"
            print(f"\n{status} - LLM used appropriate parameters")
            
            return success

async def main():
    """Run all parameter tests"""
    print("🚀 Testing LLM parameter intelligence...\n")
    
    tests = [
        {
            "query": "Show me only active employees",
            "expected": ["only_active", "full_text_name"]
        },
        {
            "query": "Who are the managers in the company?",
            "expected": ["only_managers"]
        },
        {
            "query": "List employees whose name starts with D",
            "expected": ["name_starts_with", "full_text_name"]
        },
        {
            "query": "Find employee with email d.gunalan@digihaus.de",
            "expected": ["emails", "full_text_name"]
        },
        {
            "query": "Show me employee Dave gunalan",
            "expected": ["full_text_name", "search", "name_starts_with"]
        },
    ]
    
    results = []
    for test in tests:
        result = await test_query(test["query"], test["expected"])
        results.append(result)
        await asyncio.sleep(1)  # Rate limiting
    
    # Summary
    print(f"\n\n{'='*70}")
    print("SUMMARY")
    print("=" * 70)
    print(f"Total tests: {len(results)}")
    print(f"Passed: {sum(results)}")
    print(f"Failed: {len(results) - sum(results)}")
    
    if all(results):
        print(f"\n🎉 ALL TESTS PASSED!")
        print("LLM is intelligently using Factorial API parameters!")
    else:
        print(f"\n⚠️  Some tests failed")
        print("The LLM may need better guidance in the tool schemas or system prompt")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nInterrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

