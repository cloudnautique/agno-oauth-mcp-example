import asyncio
import webbrowser
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

import httpx
from mcp.client.auth import OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import streamable_http_client
from mcp.client.session import ClientSession
from mcp.shared.auth import OAuthClientMetadata, OAuthToken, OAuthClientInformationFull

from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.models.anthropic import Claude
from agno.os import AgentOS
from agno.tools.mcp import MCPTools

# Agno transport parameter type
from agno.tools.mcp.params import StreamableHTTPClientParams

# === CONFIG ===
MCP_URL = "https://chat.obot.ai/mcp-connect/default-google-sheets-68166c0a"
REDIRECT_PORT = 4040
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}/callback"
OAUTH_SCOPES = "openid profile mcp:all"

# === TOKEN STORAGE ===
class InMemoryTokenStorage(TokenStorage):
    """Stores OAuth tokens in memory for provider usage."""
    def __init__(self):
        self._tokens: OAuthToken | None = None
        self._client_info: OAuthClientInformationFull | None = None

    async def get_tokens(self):
        return self._tokens

    async def set_tokens(self, tokens: OAuthToken):
        self._tokens = tokens

    async def get_client_info(self):
        return self._client_info

    async def set_client_info(self, info: OAuthClientInformationFull):
        self._client_info = info

# === LOCAL CALLBACK SERVER ===
class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Web server handler for catching OAuth redirect."""
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        self.server.code = params.get("code", [None])[0]
        self.server.state = params.get("state", [None])[0]
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"<h3>Authorization complete. You may close this window.</h3>")

def run_local_server_for_code():
    """Run a temporary HTTP server to catch the callback with the auth code."""
    server = HTTPServer(("localhost", REDIRECT_PORT), OAuthCallbackHandler)
    server.handle_request()
    return getattr(server, "code", None), getattr(server, "state", None)

# === OAUTH + MCP CONNECT ===
async def get_mcp_access_token():
    """Perform OAuth flow and connect to the MCP server to obtain a Bearer token."""
    storage = InMemoryTokenStorage()

    # Build OAuthClientMetadata (SDK model)
    client_metadata = OAuthClientMetadata(
        client_name="Agno OAuth MCP Client",
        redirect_uris=[REDIRECT_URI],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        scope=OAUTH_SCOPES,
    )

    # Async handlers required by the MCP SDK
    async def redirect_handler(url: str):
        print("\n➡️ Please authenticate in your browser:\n", url)
        webbrowser.open(url)

    async def callback_handler():
        print("\n🔁 Waiting for callback on:", REDIRECT_URI)
        code, state = run_local_server_for_code()
        return code, state

    # Set up the OAuth provider
    provider = OAuthClientProvider(
        server_url=MCP_URL.rstrip("/mcp"),
        client_metadata=client_metadata,
        storage=storage,
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
    )

    # Trigger the OAuth + MCP discovery flow
    async with httpx.AsyncClient(auth=provider, follow_redirects=True) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

    tokens = await storage.get_tokens()
    return tokens.access_token if tokens else None

# === AGNO APP SETUP ===

# Global variable for OAuth token
_access_token = None

# Create agent initially without MCP tools
agno_agent = Agent(
    name="Agno OAuth Agent",
    model=Claude(id="claude-sonnet-4-5"),
    db=SqliteDb(db_file="agno.db"),
    tools=[],  # Start with no tools, add MCP after OAuth
    add_history_to_context=True,
    markdown=True,
)

async def setup_oauth_and_mcp():
    """Run OAuth flow and add MCP tools to the agent on startup."""
    global _access_token

    # Get access token via OAuth flow
    _access_token = await get_mcp_access_token()
    if not _access_token:
        raise RuntimeError("OAuth authorization failed")

    print("🎉 Obtained token:", _access_token)

    # Configure StreamableHTTPClientParams with headers
    server_params = StreamableHTTPClientParams(
        url=MCP_URL,
        headers={"Authorization": f"Bearer {_access_token}"},
    )

    mcp_tools = MCPTools(
        transport="streamable-http",
        server_params=server_params,
    )

    # Add MCP tools to the agent
    agno_agent.tools.append(mcp_tools)
    print("✅ MCP tools added to agent")

# Create lifespan context manager for OAuth setup
@asynccontextmanager
async def lifespan(app):
    """Lifespan context manager to run OAuth flow on startup."""
    print("🔧 Starting OAuth flow...")
    await setup_oauth_and_mcp()
    yield
    # Cleanup on shutdown (if needed)
    print("🛑 Shutting down...")

# Create AgentOS with the agent (disable auth for local testing)
agent_os = AgentOS(agents=[agno_agent], authorization=False, lifespan=lifespan)

# Get the FastAPI app
app = agent_os.get_app()

