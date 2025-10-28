#!/bin/bash
# Test script for API key authentication setup

echo "🧪 Testing Factorial Chat Backend with API Key Auth"
echo "=================================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "   Please create .env from env.example and add your FACTORIAL_API_KEY"
    exit 1
fi

# Check if API key is set
if ! grep -q "FACTORIAL_API_KEY=" .env || grep -q "FACTORIAL_API_KEY=your_api_key_here" .env; then
    echo "⚠️  FACTORIAL_API_KEY not configured in .env"
    echo "   Please add your actual API key"
    exit 1
fi

echo "✅ .env file found and configured"
echo ""

# Test basic health endpoint
echo "📡 Testing health endpoint..."
response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health 2>/dev/null)

if [ "$response" == "200" ]; then
    echo "✅ Health endpoint responding (HTTP $response)"
else
    echo "❌ Health endpoint not responding (HTTP $response)"
    echo "   Make sure the API server is running:"
    echo "   docker-compose exec api python -m uvicorn app:app --reload"
    exit 1
fi

echo ""
echo "📋 Testing /auth/me with dummy token (API key mode)..."
# In API key mode, any Bearer token will work since auth is bypassed
response=$(curl -s -w "\nHTTP_CODE:%{http_code}" \
    -H "Authorization: Bearer test-token-123" \
    http://localhost:8000/auth/me)

http_code=$(echo "$response" | grep "HTTP_CODE:" | cut -d: -f2)
body=$(echo "$response" | sed '/HTTP_CODE:/d')

if [ "$http_code" == "200" ]; then
    echo "✅ Auth endpoint working"
    echo "   User: $body"
else
    echo "❌ Auth endpoint failed (HTTP $http_code)"
    echo "   Response: $body"
fi

echo ""
echo "🎉 Basic setup test complete!"
echo ""
echo "Next steps:"
echo "1. Try the API docs: http://localhost:8000/docs"
echo "2. Test a tool call via /chat/stream endpoint"
echo "3. Connect the Nuxt frontend"

