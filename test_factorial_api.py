#!/usr/bin/env python3
"""
Test Factorial API Connection
Verifies API key works and endpoints are accessible
"""
import asyncio
import httpx
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from config.settings import Settings

async def test_factorial_api():
    """Test Factorial API connection"""
    settings = Settings()
    
    print("=" * 70)
    print("FACTORIAL API CONNECTION TEST")
    print("=" * 70)
    print(f"\nAPI Base: {settings.factorial_api_base}")
    print(f"Using API Key: {'Yes' if settings.use_api_key_auth else 'No (OAuth)'}")
    print(f"API Key Set: {'Yes' if settings.factorial_api_key else 'No'}")
    print("-" * 70)
    
    if not settings.factorial_api_key:
        print("\n❌ No API key found!")
        print("   Please set FACTORIAL_API_KEY in your .env file")
        return False
    
    # Test 1: List employees endpoint
    print("\n[TEST 1] GET /resources/employees")
    print("-" * 70)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{settings.factorial_api_base}/resources/employees/employees",
                headers={
                    "x-api-key": settings.factorial_api_key,
                    "accept": "application/json"
                },
                params={
                    "only_active": "false",
                    "only_managers": "false"
                }
            )
            
            print(f"Status Code: {response.status_code}")
            print(f"Content-Type: {response.headers.get('content-type', 'N/A')}")
            print(f"Content Length: {len(response.content)} bytes")
            
            # Show raw response for debugging
            print(f"\nRaw Response (first 500 chars):")
            print("-" * 70)
            print(response.text[:500])
            print("-" * 70)
            
            if response.status_code >= 400:
                print(f"\n❌ API returned error status: {response.status_code}")
                print(f"Response: {response.text}")
                return False
            
            # Try to parse JSON
            try:
                data = response.json()
                print(f"\n✅ JSON parsed successfully")
                print(f"Data type: {type(data)}")
                
                if isinstance(data, list):
                    print(f"Number of employees: {len(data)}")
                    if data:
                        print(f"\nFirst employee sample:")
                        print(json.dumps(data[0], indent=2))
                elif isinstance(data, dict):
                    print(f"Response keys: {list(data.keys())}")
                    if 'data' in data:
                        employees = data['data']
                        print(f"Number of employees: {len(employees) if isinstance(employees, list) else 'N/A'}")
                
                return True
                
            except json.JSONDecodeError as e:
                print(f"\n❌ Failed to parse JSON: {e}")
                print(f"Response is not valid JSON")
                print(f"Response content-type: {response.headers.get('content-type')}")
                return False
                
        except httpx.ConnectError as e:
            print(f"\n❌ Connection failed: {e}")
            print(f"   Cannot reach Factorial API at {settings.factorial_api_base}")
            return False
        except Exception as e:
            print(f"\n❌ Test failed: {e}")
            import traceback
            traceback.print_exc()
            return False

async def test_specific_endpoints():
    """Test other specific endpoints"""
    settings = Settings()
    
    if not settings.factorial_api_key:
        return
    
    print("\n" + "=" * 70)
    print("TESTING OTHER ENDPOINTS")
    print("=" * 70)
    
    endpoints = [
        ("/resources/employees", "GET", "List employees"),
        ("/api/v1/employees", "GET", "List employees (v1)"),
        ("/v1/core/employees", "GET", "List employees (core)"),
    ]
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for endpoint, method, description in endpoints:
            print(f"\n[{method}] {endpoint}")
            print(f"Description: {description}")
            print("-" * 70)
            
            try:
                response = await client.request(
                    method,
                    f"{settings.factorial_api_base}{endpoint}",
                    headers={"x-api-key": settings.factorial_api_key}
                )
                
                print(f"Status: {response.status_code}")
                print(f"Content-Type: {response.headers.get('content-type', 'N/A')}")
                
                if response.status_code == 200:
                    try:
                        data = response.json()
                        print(f"✅ Success - Response type: {type(data)}")
                    except:
                        print(f"⚠️  Success but not JSON")
                elif response.status_code == 404:
                    print(f"❌ Endpoint not found")
                else:
                    print(f"❌ Error: {response.status_code}")
                    print(f"Response: {response.text[:200]}")
                    
            except Exception as e:
                print(f"❌ Failed: {e}")

async def test_with_tool_executor():
    """Test using the actual ToolExecutor"""
    print("\n" + "=" * 70)
    print("TESTING WITH TOOL EXECUTOR")
    print("=" * 70)
    
    from tools.executors import ToolExecutor
    settings = Settings()
    
    executor = ToolExecutor(
        settings.factorial_api_base,
        use_api_key=settings.use_api_key_auth,
        api_key=settings.factorial_api_key
    )
    
    # Test 1: List employees
    print("\n[TEST] list_employees tool")
    print("-" * 70)
    
    result = await executor.execute_tool(
        "list_employees",
        {"limit": 5},
        "test-user-id"
    )
    
    print(f"Success: {result.get('success', False)}")
    print(f"Message: {result.get('message', 'N/A')}")
    if result.get('error'):
        print(f"Error: {result.get('error')}")
    
    # Test 2: Search employee
    print("\n[TEST] whois tool")
    print("-" * 70)
    
    result = await executor.execute_tool(
        "whois",
        {"query": "john"},
        "test-user-id"
    )
    
    print(f"Success: {result.get('success', False)}")
    print(f"Message: {result.get('message', 'N/A')}")
    if result.get('error'):
        print(f"Error: {result.get('error')}")
    
    await executor.close()

async def main():
    """Run all tests"""
    # Test 1: Basic API connection
    test1_passed = await test_factorial_api()
    
    if test1_passed:
        # Test 2: Try other endpoints
        await test_specific_endpoints()
        
        # Test 3: Test with tool executor
        await test_with_tool_executor()
        
        print("\n" + "=" * 70)
        print("✅ Tests complete! Check results above.")
        print("=" * 70)
    else:
        print("\n" + "=" * 70)
        print("❌ Basic API test failed")
        print("   Fix the API connection before testing tools")
        print("=" * 70)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()

