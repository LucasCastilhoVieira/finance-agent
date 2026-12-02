import logging

import aiohttp

import config

logger = logging.getLogger(__name__)

ERROR_REPLY = "Ocorreu um erro interno. Tente novamente."
UNREACHABLE_REPLY = "Não consegui me conectar ao servidor."


async def ask_agent(http: aiohttp.ClientSession, prompt: str, session_id: str) -> str:
    headers = {"X-API-Key": config.API_SHARED_SECRET} if config.API_SHARED_SECRET else {}
    try:
        async with http.post(
            config.API_URL,
            json={"prompt": prompt, "session_id": session_id},
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=config.REQUEST_TIMEOUT_SECONDS),
        ) as response:
            if response.status != 200 or response.content_type != "application/json":
                logger.error("API error: status=%s body=%s", response.status, (await response.text())[:500])
                return ERROR_REPLY
            data = await response.json()
            return data.get("message") or "Sem resposta."
    except Exception:
        logger.exception("Could not reach the API")
        return UNREACHABLE_REPLY
