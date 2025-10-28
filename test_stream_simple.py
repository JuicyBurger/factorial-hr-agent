#!/usr/bin/env python3
"""
Simple streaming test - quick verification
"""
import asyncio
import httpx
import json

API_URL = "http://localhost:8000/chat/stream"
TOKEN = "test-token-123"

async def test_stream():
    """Quick stream test"""
    print("🧪 Testing streaming endpoint...")
    print(f"URL: {API_URL}")
    print("-" * 60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        async with client.stream(
            "POST",
            API_URL,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/json"
            },
            json={
                "message": "Hello, what is 2+2?",
                "locale": "en"
            }
        ) as response:
            print(f"Status: {response.status_code}")
            
            if response.status_code != 200:
                error = await response.aread()
                print(f"Error: {error.decode()}")
                return
            
            print("\nStreaming response:")
            print("-" * 60)
            
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    event = data.get("event")
                    
                    if event == "connected":
                        print("✅ Stream connected")
                    elif event == "token":
                        print(f"Token: {data.get('text', '')}", end="", flush=True)
                    elif event == "final":
                        print(f"\n\n✅ Final: {data.get('text', '')}")
                    else:
                        print(f"\n{event}: {data}")
            
            print("-" * 60)
            print("✅ Stream completed successfully")

if __name__ == "__main__":
    try:
        asyncio.run(test_stream())
    except KeyboardInterrupt:
        print("\n\nInterrupted")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

