import asyncio
import json
import logging

from langsmith import traceable

from app.core.config import Settings
from app.prompts.system import build_system_prompt
from app.schemas.chat import ChatResponse
from app.services import local_tools
from app.services.memory import ConversationMemory
from app.services.rag_service import RagService
from infrastructure.groq.client import GroqClient, GroqUnavailableError
from infrastructure.mcp.client import MCPClient, MCPSession

logger = logging.getLogger(__name__)

WRITE_TOOLS = {"add_expense", "add_credit_card_expense", "update_payment_status"}
MAX_TOOL_RESULT_CHARS = 6000
FALLBACK_REPLY = "Não consegui concluir essa solicitação. Pode reformular o pedido?"
LLM_DOWN_REPLY = "O serviço de IA está indisponível no momento. Tente novamente em instantes."


def _trace_inputs(inputs: dict) -> dict:
    return {k: v for k, v in inputs.items() if isinstance(v, (str, int, float, bool, list, dict))}


_traced = {"process_inputs": _trace_inputs}


class AgentUseCase:
    def __init__(
        self,
        settings: Settings,
        llm: GroqClient,
        mcp: MCPClient,
        memory: ConversationMemory,
        rag: RagService,
    ):
        self._settings = settings
        self._llm = llm
        self._mcp = mcp
        self._memory = memory
        self._rag = rag
        self._background: set[asyncio.Task] = set()

    @traceable(name="agent-execute", run_type="chain", **_traced)
    async def execute(self, prompt: str, session_id: str) -> ChatResponse:
        messages = [
            {"role": "system", "content": build_system_prompt()},
            *self._memory.get(session_id),
            {"role": "user", "content": prompt},
        ]
        try:
            async with self._mcp.session() as mcp_session:
                tools = [*await mcp_session.list_tools(), *local_tools.SCHEMAS]
                reply, wrote = await self._run_loop(messages, tools, mcp_session)
        except GroqUnavailableError:
            logger.error("All Groq keys failed")
            return ChatResponse(message=LLM_DOWN_REPLY)

        self._memory.append_turn(session_id, prompt, reply)
        if wrote:
            self._schedule_reindex()
        return ChatResponse(message=reply)

    async def _run_loop(self, messages: list, tools: list, mcp_session: MCPSession) -> tuple[str, bool]:
        wrote = False
        for _ in range(self._settings.AGENT_MAX_STEPS):
            message = (await self._call_llm(messages, tools)).choices[0].message
            if not message.tool_calls:
                return message.content or FALLBACK_REPLY, wrote

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {"name": call.function.name, "arguments": call.function.arguments},
                        }
                        for call in message.tool_calls
                    ],
                }
            )
            for call in message.tool_calls:
                name = call.function.name
                result, ok = await self._call_tool(mcp_session, name, call.function.arguments)
                wrote = wrote or (ok and name in WRITE_TOOLS)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        logger.warning("Agent hit AGENT_MAX_STEPS=%d without a final answer", self._settings.AGENT_MAX_STEPS)
        return FALLBACK_REPLY, wrote

    @traceable(name="groq-llm-call", run_type="llm", **_traced)
    async def _call_llm(self, messages: list, tools: list):
        return await self._llm.create(
            model=self._settings.LLM_MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=self._settings.LLM_TEMPERATURE,
            max_tokens=self._settings.LLM_MAX_TOKENS,
        )

    @traceable(name="tool-call", run_type="tool", **_traced)
    async def _call_tool(self, mcp_session: MCPSession, name: str, raw_arguments: str) -> tuple[str, bool]:
        try:
            arguments = json.loads(raw_arguments or "{}")
            logger.info("Tool call: %s", name)
            if name in local_tools.NAMES:
                result = await local_tools.run(self._rag, name, arguments)
            else:
                result = await mcp_session.call_tool(name, arguments)
        except Exception as error:
            logger.warning("Tool %s failed: %s", name, error)
            return f"Error running tool '{name}': {error}", False
        if len(result) > MAX_TOOL_RESULT_CHARS:
            result = result[:MAX_TOOL_RESULT_CHARS] + "\n[truncated]"
        return result, True

    def _schedule_reindex(self) -> None:
        task = asyncio.create_task(self._rag.reindex_all())
        self._background.add(task)
        task.add_done_callback(self._background.discard)
