import logging

from groq import AsyncGroq, AuthenticationError, RateLimitError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GroqUnavailableError(RuntimeError):
    pass


class GroqClient:
    def __init__(self, api_keys: list[str] | None = None):
        self._keys = api_keys or get_settings().groq_keys
        if not self._keys:
            raise ValueError("GROQ_API_KEYS is empty")
        self._clients = [AsyncGroq(api_key=key) for key in self._keys]

    async def create(self, **kwargs):
        last_error: Exception | None = None
        for index, client in enumerate(self._clients):
            try:
                return await client.chat.completions.create(**kwargs)
            except (RateLimitError, AuthenticationError) as error:
                logger.warning("Groq key #%d failed (%s); trying next", index, type(error).__name__)
                last_error = error
        raise GroqUnavailableError("All Groq API keys failed") from last_error
