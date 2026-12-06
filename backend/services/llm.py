"""REST-facing AI adapters. Model traffic stays inside the MCP server."""

from backend.mcp.client import MCPClient


class LLMService:
    def __init__(self, client: MCPClient):
        self.client = client

    async def explain(self, request):
        return await self.client.call(
            "explain_violation", request.model_dump(mode="json")
        )

    async def answer(self, request):
        return await self.client.call(
            "answer_code_question", request.model_dump(mode="json")
        )
