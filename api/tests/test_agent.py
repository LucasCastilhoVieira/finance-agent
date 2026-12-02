from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.services.memory import ConversationMemory
from app.usecases.agent_usecase import FALLBACK_REPLY, AgentUseCase


def llm_response(content=None, tool_calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls))])


def tool_call(name, arguments="{}", call_id="1"):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


class FakeLLM:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    async def create(self, **kwargs):
        self.calls.append([dict(m) for m in kwargs["messages"]])
        return self.responses.pop(0)


class FakeSession:
    async def list_tools(self):
        return []

    async def call_tool(self, name, arguments):
        if name == "boom":
            raise RuntimeError("sheet down")
        return f"result of {name}"


class FakeMCP:
    @asynccontextmanager
    async def session(self):
        yield FakeSession()


class FakeRag:
    reindexed = 0

    async def reindex_all(self):
        FakeRag.reindexed += 1


def make_usecase(responses, max_steps=3):
    settings = Settings(GROQ_API_KEYS="k", AGENT_MAX_STEPS=max_steps)
    memory = ConversationMemory(10, 10, 100)
    llm = FakeLLM(responses)
    return AgentUseCase(settings, llm, FakeMCP(), memory, FakeRag()), llm, memory


async def test_plain_answer_is_stored_in_memory_and_reused():
    usecase, llm, _ = make_usecase([llm_response("oi"), llm_response("tudo bem")])
    assert (await usecase.execute("olá", "s1")).message == "oi"
    await usecase.execute("e aí?", "s1")
    roles = [m["role"] for m in llm.calls[1]]
    assert roles == ["system", "user", "assistant", "user"]


async def test_tool_call_then_answer():
    usecase, llm, _ = make_usecase([llm_response(tool_calls=[tool_call("get_summary")]), llm_response("pronto")])
    assert (await usecase.execute("resumo", "s")).message == "pronto"
    assert llm.calls[1][-1] == {"role": "tool", "tool_call_id": "1", "content": "result of get_summary"}


async def test_tool_error_is_returned_to_model_not_raised():
    usecase, llm, _ = make_usecase([llm_response(tool_calls=[tool_call("boom")]), llm_response("falhou")])
    assert (await usecase.execute("x", "s")).message == "falhou"
    assert "sheet down" in llm.calls[1][-1]["content"]


async def test_step_limit_prevents_infinite_loop():
    looping = [llm_response(tool_calls=[tool_call("get_summary")]) for _ in range(5)]
    usecase, llm, _ = make_usecase(looping, max_steps=3)
    assert (await usecase.execute("x", "s")).message == FALLBACK_REPLY
    assert len(llm.calls) == 3


async def test_write_tool_triggers_reindex():
    FakeRag.reindexed = 0
    usecase, *_ = make_usecase([llm_response(tool_calls=[tool_call("add_expense")]), llm_response("feito")])
    await usecase.execute("add", "s")
    for task in list(usecase._background):
        await task
    assert FakeRag.reindexed == 1
