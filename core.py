import os

from pyrogram import Client

import config


os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)


bot = Client(
    name="saverbot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
    workers=8,
)


userbot = Client(
    name="saveruser",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    session_string=config.SESSION_STRING,
    workers=4,
    no_updates=True,
)


CANCEL = {}
ACTIVE = set()
