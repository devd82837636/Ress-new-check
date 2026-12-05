import os
from dotenv import load_dotenv

load_dotenv()


def required(name: str) -> str:
    value = os.getenv(name)

    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")

    return value


API_ID = int(required("API_ID"))
API_HASH = required("API_HASH")
BOT_TOKEN = required("BOT_TOKEN")
SESSION_STRING = required("SESSION_STRING")

OWNER_ID = int(required("OWNER_ID"))
MONGO_URI = required("MONGO_URI")
DB_NAME = os.getenv("DB_NAME", "saverbot")

LOG_CHANNEL = int(os.getenv("LOG_CHANNEL", "0"))

FREE_DAILY_LIMIT = int(os.getenv("FREE_DAILY_LIMIT", "20"))
FREE_BATCH_LIMIT = int(os.getenv("FREE_BATCH_LIMIT", "10"))
PREMIUM_BATCH_LIMIT = int(os.getenv("PREMIUM_BATCH_LIMIT", "5000"))

DELAY = float(os.getenv("DELAY", "4"))
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "2"))

CHANNEL_LINK = os.getenv(
    "CHANNEL_LINK",
    "https://t.me/yourchannel"
)

YOUTUBE_LINK = os.getenv(
    "YOUTUBE_LINK",
    "https://youtube.com/@yourchannel"
)

DOWNLOAD_DIR = "downloads"
