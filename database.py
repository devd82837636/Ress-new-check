from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient

import config


mongo_client = AsyncIOMotorClient(config.MONGO_URI)
database = mongo_client[config.DB_NAME]
users = database["users"]


DEFAULTS = {
    "target_chat": None,
    "caption_above": False,
    "replace": {},
    "delete_words": [],
    "footer": None,
    "premium_until": None,
    "used_today": 0,
    "last_reset": "",
}


def utc_now():
    return datetime.now(timezone.utc)


def today_string():
    return utc_now().strftime("%Y-%m-%d")


async def get_user(uid: int, name: str = ""):
    doc = await users.find_one({"_id": uid})

    if not doc:
        doc = {
            "_id": uid,
            "name": name,
            "joined": utc_now().isoformat(),
            **DEFAULTS,
        }

        await users.insert_one(doc)

    changed_fields = {}

    for key, default_value in DEFAULTS.items():
        if key not in doc:
            doc[key] = default_value
            changed_fields[key] = default_value

    today = today_string()

    if doc.get("last_reset") != today:
        doc["used_today"] = 0
        doc["last_reset"] = today

        changed_fields["used_today"] = 0
        changed_fields["last_reset"] = today

    if changed_fields:
        await users.update_one(
            {"_id": uid},
            {"$set": changed_fields},
        )

    return doc


async def set_field(uid: int, field: str, value):
    await users.update_one(
        {"_id": uid},
        {"$set": {field: value}},
        upsert=True,
    )


async def is_premium(uid: int) -> bool:
    doc = await get_user(uid)
    premium_until = doc.get("premium_until")

    if not premium_until:
        return False

    try:
        expiry = datetime.fromisoformat(premium_until)

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        return expiry > utc_now()

    except ValueError:
        return False


async def premium_days_left(uid: int) -> int:
    doc = await get_user(uid)
    premium_until = doc.get("premium_until")

    if not premium_until:
        return 0

    try:
        expiry = datetime.fromisoformat(premium_until)

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        remaining = expiry - utc_now()

        if remaining.total_seconds() <= 0:
            return 0

        return max(1, int(remaining.total_seconds() / 86400))

    except ValueError:
        return 0


async def add_premium(uid: int, days: int):
    doc = await get_user(uid)
    current_expiry = doc.get("premium_until")
    start_date = utc_now()

    if current_expiry:
        try:
            parsed_expiry = datetime.fromisoformat(current_expiry)

            if parsed_expiry.tzinfo is None:
                parsed_expiry = parsed_expiry.replace(tzinfo=timezone.utc)

            if parsed_expiry > start_date:
                start_date = parsed_expiry

        except ValueError:
            pass

    new_expiry = start_date + timedelta(days=days)

    await set_field(
        uid,
        "premium_until",
        new_expiry.isoformat(),
    )


async def remove_premium(uid: int):
    await set_field(uid, "premium_until", None)


async def consume_quota(uid: int) -> bool:
    if await is_premium(uid):
        return True

    doc = await get_user(uid)

    if doc.get("used_today", 0) >= config.FREE_DAILY_LIMIT:
        return False

    await users.update_one(
        {"_id": uid},
        {"$inc": {"used_today": 1}},
    )

    return True


async def reset_limit(uid: int):
    await users.update_one(
        {"_id": uid},
        {
            "$set": {
                "used_today": 0,
                "last_reset": today_string(),
            }
        },
        upsert=True,
    )


async def total_users() -> int:
    return await users.count_documents({})
