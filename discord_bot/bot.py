import logging

import aiohttp
import discord

import config
from api_client import ask_agent
from text_utils import split_message, strip_bot_mention

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
logger = logging.getLogger("bot")

intents = discord.Intents.default()
intents.message_content = True


class FinanceBot(discord.Client):
    async def setup_hook(self) -> None:
        self.http_session = aiohttp.ClientSession()

    async def close(self) -> None:
        await self.http_session.close()
        await super().close()

    async def on_ready(self) -> None:
        logger.info("Bot online: %s", self.user)
        if not config.ALLOWED_USER_IDS:
            logger.warning("ALLOWED_USER_IDS is empty: the bot will refuse every user")

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or self.user not in message.mentions:
            return

        if message.author.id not in config.ALLOWED_USER_IDS:
            logger.warning("Unauthorized user %s (ALLOWED_USER_IDS has %d entries)", message.author.id, len(config.ALLOWED_USER_IDS))
            await message.reply("Você não tem permissão para usar este bot.")
            return

        prompt = strip_bot_mention(message.content, self.user.id)
        if not prompt:
            await message.reply("Me diga o que você precisa sobre suas finanças.")
            return

        async with message.channel.typing():
            reply = await ask_agent(self.http_session, prompt, session_id=str(message.author.id))

        first, *rest = split_message(reply)
        await message.reply(first)
        for part in rest:
            await message.channel.send(part)


if __name__ == "__main__":
    FinanceBot(intents=intents).run(config.DISCORD_TOKEN, log_handler=None)
