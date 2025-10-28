# Factorial HR Chat Backend

AI-powered chat interface backend for Factorial HR platform using FastAPI, PostgreSQL with pgvector, and remote LLM server.

## Features

- **OAuth2 Authentication** with Factorial HR
- **Streaming Chat** with Server-Sent Events (SSE)
- **Tool Router** using embeddings similarity search
- **Multi-step Tool Execution** for complex workflows
- **Rate Limiting** and security measures
- **Token Encryption** at rest
- **Idempotency** for safe retries

## Architecture

```
User → Nuxt Frontend → FastAPI Backend → Remote LLM Server
                    ↓
                PostgreSQL + pgvector
                    ↓
                Factorial HR API
```

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL with pgvector extension
- Redis (for rate limiting)
- Remote LLM server (Ollama-compatible)

### Development Setup

1. **Clone and setup environment:**
   ```bash
   cd backend
   cp env.example .env
   # Edit .env with your configuration
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start services with Docker:**
   ```bash
   docker-compose up -d postgres redis
   ```

4. **Initialize database:**
   ```bash
   python scripts/init_db.py
   ```

5. **Embed tools (requires LLM server):**
   ```bash
   python scripts/embed_tools.py
   ```

6. **Start the API:**
   ```bash
   uvicorn app:app --reload
   ```

### Production Setup

1. **Build and run with Docker:**
   ```bash
   docker-compose up -d
   ```

2. **Or run directly:**
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8000
   ```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | Required |
| `FACTORIAL_CLIENT_ID` | Factorial OAuth client ID | Required |
| `FACTORIAL_CLIENT_SECRET` | Factorial OAuth client secret | Required |
| `LLM_BASE_URL` | Remote LLM server URL | Required |
| `JWT_SECRET` | JWT signing secret | Required |
| `ENCRYPTION_KEY` | Token encryption key (32 bytes) | Required |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379` |
| `RATE_LIMIT_PER_MINUTE` | Rate limit per user | `60` |
| `TOOL_SIMILARITY_THRESHOLD` | Tool selection threshold | `0.7` |

### Factorial OAuth Setup

1. Create OAuth app in Factorial admin panel
2. Set redirect URI: `https://your-domain/auth/factorial/callback`
3. Request scopes: `read:employees read:attendance write:attendance`
4. Add client ID and secret to `.env`

## API Endpoints

### Authentication
- `GET /auth/factorial` - Start OAuth flow
- `GET /auth/factorial/callback` - OAuth callback
- `GET /auth/me` - Get current user info
- `POST /auth/logout` - Logout user

### Chat
- `POST /chat/stream` - Streaming chat endpoint (SSE)
- `GET /chat/threads` - Get user's chat threads
- `GET /chat/threads/{thread_id}/messages` - Get thread messages

### Admin
- `POST /tools/embed` - Embed all tools
- `GET /health` - Health check

## Tool System

### Available Tools

1. **Attendance**
   - `toggle_clock` - Clock in/out
   - `get_today_shift_status` - Get current status
   - `get_attendance_history` - Get history

2. **Employees**
   - `whois` - Search employee
   - `list_employees` - List employees
   - `get_employee_details` - Get employee details

### Adding New Tools

1. Add tool schema to `llm/tools.py`
2. Implement executor in `tools/executors.py`
3. Add to `TOOL_SCHEMAS` in `app.py`
4. Embed tools: `python scripts/embed_tools.py`

## Database Schema

### Key Tables

- `app_user` - User accounts
- `oauth_token` - Encrypted OAuth tokens
- `chat_thread` - Chat conversations
- `chat_message` - Individual messages
- `tool_call` - Tool execution audit
- `tool_registry` - Available tools
- `tool_embedding` - Vector embeddings

### Vector Search

Uses pgvector for similarity search:
```sql
SELECT name, 1 - (embedding <=> query_vector) as similarity
FROM tool_embedding
WHERE 1 - (embedding <=> query_vector) > threshold
ORDER BY embedding <=> query_vector
LIMIT 6;
```

## Security Features

- **OAuth2 PKCE** flow
- **JWT tokens** with expiration
- **Token encryption** at rest (AES-GCM)
- **Rate limiting** per user/IP
- **Request idempotency** for safe retries
- **Input validation** and sanitization
- **CORS protection**

## Monitoring

### Health Checks

- `GET /` - Basic health
- `GET /health` - Detailed health (LLM + DB)

### Logging

Structured JSON logs with:
- Request/response times
- Tool execution results
- Error details
- User actions (audit trail)

## Development

### Running Tests

```bash
pytest tests/
```

### Code Quality

```bash
black .
flake8 .
mypy .
```

### Database Migrations

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migration
alembic upgrade head
```

## Troubleshooting

### Common Issues

1. **LLM server not accessible**
   - Check `LLM_BASE_URL` in `.env`
   - Verify server is running and accessible

2. **Database connection failed**
   - Check `DATABASE_URL` format
   - Ensure PostgreSQL is running
   - Verify pgvector extension is installed

3. **Tool embedding failed**
   - Run `python scripts/embed_tools.py`
   - Check LLM server connectivity

4. **OAuth callback errors**
   - Verify redirect URI in Factorial app
   - Check `APP_BASE_URL` in `.env`

### Debug Mode

```bash
export DEBUG=1
uvicorn app:app --reload --log-level debug
```

## License

MIT License - see LICENSE file for details.
