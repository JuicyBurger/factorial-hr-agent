# Quick Start Guide: Agent Improvements

## 🚀 What's New?

Your agent now:
1. ✅ **Auto-resolves employee IDs** from names/emails
2. ✅ **Chains multiple tools** to complete complex tasks
3. ✅ **Uses 11 Factorial API parameters** intelligently
4. ✅ **Validates inputs** before API calls
5. ✅ **Streams progress** with tool call events

## 📋 Required Steps

### 1. Re-Embed Tools (Critical!)
The tool descriptions and examples have been significantly enhanced. Re-embedding ensures the tool router can find the right tools:

```bash
cd backend
python scripts/embed_tools.py
```

**Expected output:**
```
Connecting to LLM server...
✅ LLM server connected
✅ All tools embedded successfully
```

### 2. Restart Backend
```bash
cd backend
# If using uvicorn directly:
uvicorn app:app --reload --port 8000

# Or your existing start command
```

### 3. Test the Improvements

#### Quick Test (CLI)
```bash
cd backend
python test_chaining.py
```

**Should show:**
- ✅ Auto-resolution working (Dave gunalan found)
- ✅ Tool call event stream
- ✅ Natural language response

#### Browser Test
Start your frontend and try these queries:

**Test 1: Auto-Resolution**
```
You: "Give me Dave gunalan details"
Expected: Finds Dave automatically, shows email and position
```

**Test 2: Parameter Intelligence**
```
You: "Show only active employees"
Expected: Uses only_active=true parameter
```

**Test 3: Chaining (Future)**
```
You: "Show me attendance for Dave last week"
Expected: Chains tools - finds Dave → fetches attendance
```

**Test 4: Clarification**
```
You: "Show details for employee with name containing 'a'"
Expected: Asks which employee (multiple matches)
```

## 🎯 New Capabilities

### 1. Smart Employee Search
```
Query: "Find employee d.gunalan@digihaus.de"
→ Uses emails[] parameter
→ Instant match

Query: "Show employees whose name starts with D"
→ Uses name_starts_with="D"
→ Returns Dave, others starting with D

Query: "Who are the managers?"
→ Uses only_managers=true
→ Returns only manager employees
```

### 2. Tool Chaining
The agent can now chain tools automatically:

```
User: "Get Dave's details"
→ Tool 1: get_employee_details(search="Dave")
     → Searches internally, finds ID
     → Fetches details
→ Formats response naturally
```

### 3. Clarification Handling
```
User: "Show me employee John"
→ Finds 3 Johns
→ "I found 3 employees named John:
    1. John Smith (ID: 123) - john.smith@company.com
    2. John Doe (ID: 456) - john.doe@company.com
    3. John Williams (ID: 789) - john.williams@company.com
   
   Please specify which one by ID or email."
```

## 🧪 Test Coverage

Run all tests:
```bash
cd backend

# Test chaining and clarification
python test_chaining.py

# Test API parameter intelligence
python test_api_parameters.py

# Test complete flow
python test_complete_flow.py

# Test Factorial API connection
python test_factorial_api.py
```

## 📊 Monitoring

Check tool usage in database:
```sql
-- Recent tool calls
SELECT 
    tool_name,
    status,
    created_at,
    error_message
FROM tool_call
ORDER BY created_at DESC
LIMIT 20;

-- Tool success rate
SELECT 
    tool_name,
    status,
    COUNT(*) as count
FROM tool_call
GROUP BY tool_name, status
ORDER BY tool_name, status;
```

## 🔧 Configuration

### Adjust Safety Limits
Edit `backend/app.py:181`:
```python
max_tool_calls = 8  # Default: 8, increase for complex chains
```

### Re-enable Tool Router
Edit `backend/app.py:134-146` to uncomment the tool router:
```python
# Current: Using all tools (bypassed)
selected_tools = list(TOOL_SCHEMAS.keys())

# To re-enable router:
selected_tools = await tool_router.shortlist_tools(
    user_message, 
    top_k=6,
    user_id=current_user["id"]
)
```

## ⚠️ Troubleshooting

### "Tool not found" errors
→ Run `python scripts/embed_tools.py` again

### Slow responses
→ Check if LLM server (Ollama) is running
→ Reduce `max_tool_calls` to 4-6

### 400 errors from Factorial API
→ Check `FACTORIAL_API_BASE` in `.env`
→ Should be: `https://api.demo.factorial.dev/api/2025-10-01`

### Chaining not working
→ Check backend console for `[APP] LLM call #X` messages
→ Verify system prompt in `backend/app.py:156-171`

## 📖 Documentation

- **Full Strategy**: `backend/AGENT_STRATEGY.md`
- **Implementation Details**: `backend/IMPLEMENTATION_SUMMARY.md`
- **This Guide**: `backend/QUICKSTART.md`

## 🎉 Success Indicators

You'll know it's working when:
- ✅ "Give me Dave gunalan details" works without errors
- ✅ Backend console shows `[APP] LLM call #1, messages: 2`
- ✅ Frontend displays tool call cards
- ✅ Natural responses like "Here are Dave gunalan's details: ..."
- ✅ Tests pass with ✅ marks

---

**Next**: Try the agent in your browser and see the improvements! 🚀

