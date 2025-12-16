# Agno OAuth Agent with MCP Server Integration

This project implements an Agno AI agent that connects to an MCP (Model Context Protocol) server via OAuth authentication to access Google Sheets.

## Overview

The agent uses OAuth 2.0 to authenticate with an MCP server, obtains a Bearer token, and uses it to access Google Sheets through MCP tools. The agent is exposed as a FastAPI application with full API support.

## Architecture

```
┌─────────────────┐
│  FastAPI Server │
│   (Agno Agent)  │
└────────┬────────┘
         │
         ├─── OAuth Flow (startup)
         │    └─── Browser → MCP Server → Callback
         │
         └─── MCP Tools (authenticated)
              └─── Google Sheets API
```

**Key Components:**

1. **OAuth Flow**: Runs at server startup using a lifespan context manager
2. **MCP Connection**: Streamable HTTP transport with Bearer token authentication
3. **Agent**: Claude Sonnet 4.5 with MCP tools for Google Sheets access
4. **API**: FastAPI endpoints for agent interaction

## Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) package manager
- Anthropic API key
- Access to an MCP server with OAuth enabled

## Installation

1. **Clone and navigate to the repository:**
   ```bash
   cd /path/to/lf-agno
   ```

2. **Install dependencies:**
   ```bash
   uv sync
   ```

3. **Set up environment variables:**
   ```bash
   export ANTHROPIC_API_KEY="your-anthropic-api-key"
   ```

## Configuration

Edit `agno_agent.py` to configure your MCP server:

```python
# MCP Server Configuration
MCP_URL = "https://your-mcp-server.com/mcp-connect/your-resource"
REDIRECT_PORT = 4040
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}/callback"
OAUTH_SCOPES = "openid profile mcp:all"
```

## Running the Server

Start the FastAPI development server:

```bash
uv run fastapi dev agno_agent.py
```

**What happens on startup:**

1. FastAPI server starts
2. OAuth flow initiates automatically
3. Browser opens for authentication
4. After authentication, callback is caught on localhost:4040
5. Bearer token is obtained and stored
6. MCP tools are initialized with the token
7. Server becomes ready at `http://127.0.0.1:8000`

Expected console output:
```
🔧 Starting OAuth flow...
➡️ Please authenticate in your browser: [URL]
🔁 Waiting for callback on: http://localhost:4040/callback
🎉 Obtained token: [your-token]
✅ MCP tools added to agent
```

## Using the Agent

### API Documentation

Interactive API docs: `http://127.0.0.1:8000/docs`

### Creating a Session and Sending Messages

1. **Create a session:**
   ```bash
   curl -X POST http://127.0.0.1:8000/sessions \
     -H "Content-Type: application/json" \
     -d '{"agent_id": "agno-oauth-agent"}'
   ```

2. **Send a message:**
   ```bash
   curl -X POST http://127.0.0.1:8000/agents/agno-oauth-agent/runs \
     -F 'message=List all my Google Sheets' \
     -F 'stream=false'
   ```

### Example Queries

- "List all my Google Sheets"
- "Show me the worksheets in [spreadsheet name]"
- "Read the data from [sheet name]"
- "Create a new spreadsheet called [name]"

## Project Structure

```
lf-agno/
├── agno_agent.py          # Main application file
├── agno.db               # SQLite database (created on first run)
├── pyproject.toml        # Project dependencies
├── uv.lock              # Dependency lock file
└── CLAUDE.md            # This file
```

## Key Implementation Details

### OAuth Flow (`agno_agent.py:66-105`)

The OAuth flow:
1. Creates an `OAuthClientProvider` with client metadata
2. Opens browser for user authentication
3. Runs a local HTTP server to catch the callback
4. Exchanges authorization code for access token
5. Returns the access token

### Lifespan Management (`agno_agent.py:150-157`)

Uses FastAPI's lifespan context manager to:
- Run OAuth flow before server accepts requests
- Add MCP tools to the agent after authentication
- Ensure tools are available before any API calls

### MCP Tools Integration (`agno_agent.py:140-147`)

- Uses `StreamableHTTPClientParams` with Bearer token in headers
- Connects to MCP server via streamable HTTP transport
- Appends tools to agent dynamically after OAuth completes

## Troubleshooting

### "Could not resolve authentication method"

**Issue**: Anthropic API key not set

**Solution**: Export the environment variable:
```bash
export ANTHROPIC_API_KEY="your-key-here"
```

### "OAuth authorization failed"

**Issue**: OAuth flow didn't complete or was denied

**Solution**:
- Check that the MCP_URL is correct
- Verify you have access to the MCP server
- Ensure the redirect URI matches your configuration
- Check browser for authentication errors

### "asyncio.run() cannot be called from a running event loop"

**Issue**: Trying to run OAuth at module level

**Solution**: This is fixed by using the lifespan context manager. The OAuth flow runs within the existing event loop.

### Tools not showing in agent responses

**Issue**: MCP tools not properly initialized

**Solution**: Check server logs for:
- "🔧 Starting OAuth flow..."
- "✅ MCP tools added to agent"

If these messages don't appear, the lifespan hook didn't run.

## Development Notes

- **Authorization is disabled** for local testing (`authorization=False`)
- For production, enable authorization and configure API keys
- The agent stores session history in SQLite (`agno.db`)
- OAuth tokens are stored in memory only (not persisted)

## Available MCP Tools

The agent has access to these Google Sheets tools (provided by the MCP server):

- `list_spreadsheets`: List all accessible Google Sheets
- `get_spreadsheet`: Get details about a specific spreadsheet
- `read_range`: Read data from a sheet range
- `write_range`: Write data to a sheet range
- `create_spreadsheet`: Create a new spreadsheet
- And more (depends on MCP server implementation)

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]
