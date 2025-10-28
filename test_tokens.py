#!/usr/bin/env python3
"""Test token streaming with a simple message"""
import asyncio
import httpx
import json

async def test():
    print("Testing token streaming with simple message...")
    print("-" * 60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        async with client.stream(
            "POST",
            "http://localhost:8000/chat/stream",
            headers={
                "Authorization": "Bearer test-token",
                "Content-Type": "application/json"
            },
            json={
                "message": "Just say: Hello there!",
                "locale": "en"
            }
        ) as response:
            print(f"Status: {response.status_code}\n")
            
            tokens_count = 0
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    event = data.get("event")
                    
                    if event == "connected":
                        print("✅ Connected")
                    elif event == "token":
                        tokens_count += 1
                        print(f"Token #{tokens_count}: '{data.get('text')}'")
                    elif event == "tool_call":
                        print(f"Tool call: {data.get('tool_name')}")
                    elif event == "final":
                        print(f"\n✅ Final: {data.get('text')}")
            
            print(f"\nTotal tokens received: {tokens_count}")
            if tokens_count > 0:
                print("✅ TOKEN STREAMING WORKS!")
            else:
                print("❌ No tokens received")

if __name__ == "__main__":
    asyncio.run(test())

