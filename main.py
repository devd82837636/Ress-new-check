import asyncio
import logging

from pyrogram import idle

import handlers  # noqa: F401
from core import bot, userbot


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logging.getLogger("pyrogram").setLevel(logging.WARNING)


async def main():
    await userbot.start()
    user_account = await userbot.get_me()

    await bot.start()
    bot_account = await bot.get_me()

    print(
        f"User account: {user_account.first_name} "
        f"({user_account.id})"
    )

    print(
        f"Bot started: @{bot_account.username} "
        f"({bot_account.id})"
    )

    try:
        await idle()

    finally:
        await bot.stop()
        await userbot.stop()


if __name__ == "__main__":
    asyncio.run(main())
