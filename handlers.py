import asyncio
import logging
import os

from pyrogram import filters
from pyrogram.errors import FloodWait
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
import database as db

from core import ACTIVE, CANCEL, bot, userbot
from helpers import (
    build_caption,
    parse_link,
    progress_bar,
    safe_remove,
)


logger = logging.getLogger(__name__)

GLOBAL_SEMAPHORE = asyncio.Semaphore(config.MAX_CONCURRENT)


COMMANDS = [
    "start",
    "help",
    "premium",
    "stop",
    "set_chat",
    "remove_chat",
    "caption_above",
    "set_replace",
    "remove_replace",
    "set_delete",
    "remove_delete",
    "set_footer",
    "remove_footer",
    "reset_limit",
    "add",
    "rem",
    "stats",
]


START_TEXT = """Hi {name}

Main authorised public Telegram posts ko aapke private chat ya configured target chat mein save kar sakta hoon.

Single post:
https://t.me/ChannelName/101

Batch:
https://t.me/ChannelName/101-110

Premium batch limit: {limit} posts
Use /help to see all commands."""


HELP_TEXT = """Available commands:

/start - Start the bot
/help - Show commands
/premium - Check plan and daily quota
/stop - Stop your current batch

/set_chat CHAT_ID - Set target chat
/remove_chat - Remove target chat

/caption_above - Toggle caption position
/set_replace OLD | NEW - Add replacement rule
/remove_replace OLD - Remove replacement rule

/set_delete TEXT - Delete text from captions
/remove_delete TEXT - Remove deletion rule

/set_footer TEXT - Add caption footer
/remove_footer - Remove caption footer"""


START_BUTTONS = InlineKeyboardMarkup(
    [
        [
            InlineKeyboardButton(
                "Telegram",
                url=config.CHANNEL_LINK,
            ),
            InlineKeyboardButton(
                "YouTube",
                url=config.YOUTUBE_LINK,
            ),
        ]
    ]
)


def owner_filter():
    return filters.user(config.OWNER_ID)


async def send_flood_safe(function, *args, **kwargs):
    while True:
        try:
            return await function(*args, **kwargs)

        except FloodWait as error:
            await asyncio.sleep(error.value + 2)


@bot.on_message(filters.command("start") & filters.private)
async def start_command(_, message):
    await db.get_user(
        message.from_user.id,
        message.from_user.first_name or "",
    )

    await message.reply_text(
        START_TEXT.format(
            name=message.from_user.first_name or "User",
            limit=config.PREMIUM_BATCH_LIMIT,
        ),
        reply_markup=START_BUTTONS,
        disable_web_page_preview=True,
    )


@bot.on_message(filters.command("help") & filters.private)
async def help_command(_, message):
    await message.reply_text(HELP_TEXT)


@bot.on_message(filters.command("premium") & filters.private)
async def premium_command(_, message):
    uid = message.from_user.id
    premium = await db.is_premium(uid)

    if premium:
        days = await db.premium_days_left(uid)

        await message.reply_text(
            "Premium active\n"
            f"Remaining: approximately {days} day(s)"
        )
        return

    user = await db.get_user(uid)
    used = user.get("used_today", 0)
    remaining = max(0, config.FREE_DAILY_LIMIT - used)

    await message.reply_text(
        "Free plan\n"
        f"Today's remaining quota: {remaining}/"
        f"{config.FREE_DAILY_LIMIT}\n"
        f"Maximum batch size: {config.FREE_BATCH_LIMIT}"
    )


@bot.on_message(filters.command("stop") & filters.private)
async def stop_command(_, message):
    uid = message.from_user.id

    if uid not in ACTIVE:
        await message.reply_text(
            "Aapka koi batch abhi run nahi ho raha."
        )
        return

    CANCEL[uid] = True

    await message.reply_text(
        "Current batch ko stop kiya ja raha hai."
    )


@bot.on_message(filters.command("set_chat") & filters.private)
async def set_chat_command(_, message):
    if len(message.command) < 2:
        await message.reply_text(
            "Usage:\n/set_chat -1001234567890\n\n"
            "Bot ko target group/channel mein admin banayein."
        )
        return

    try:
        chat_id = int(message.command[1])
    except ValueError:
        await message.reply_text(
            "Chat ID valid number hona chahiye."
        )
        return

    try:
        chat = await bot.get_chat(chat_id)

        await bot.send_message(
            chat_id,
            "Target chat connection test successful.",
        )

    except Exception as error:
        await message.reply_text(
            "Bot target chat access nahi kar pa raha.\n"
            f"Error: {error}"
        )
        return

    await db.set_field(
        message.from_user.id,
        "target_chat",
        chat_id,
    )

    await message.reply_text(
        f"Target chat set: {chat.title or chat_id}"
    )


@bot.on_message(filters.command("remove_chat") & filters.private)
async def remove_chat_command(_, message):
    await db.set_field(
        message.from_user.id,
        "target_chat",
        None,
    )

    await message.reply_text(
        "Target chat remove ho gaya. Files private chat mein aayengi."
    )


@bot.on_message(filters.command("caption_above") & filters.private)
async def caption_above_command(_, message):
    user = await db.get_user(message.from_user.id)
    new_value = not user.get("caption_above", False)

    await db.set_field(
        message.from_user.id,
        "caption_above",
        new_value,
    )

    status = "ON" if new_value else "OFF"

    await message.reply_text(
        f"Caption above media: {status}"
    )


@bot.on_message(filters.command("set_replace") & filters.private)
async def set_replace_command(_, message):
    parts = message.text.split(None, 1)

    if len(parts) < 2 or "|" not in parts[1]:
        await message.reply_text(
            "Usage:\n/set_replace old text | new text"
        )
        return

    old_text, new_text = [
        value.strip()
        for value in parts[1].split("|", 1)
    ]

    if not old_text:
        await message.reply_text(
            "Old text empty nahi ho sakta."
        )
        return

    user = await db.get_user(message.from_user.id)
    rules = dict(user.get("replace") or {})
    rules[old_text] = new_text

    await db.set_field(
        message.from_user.id,
        "replace",
        rules,
    )

    await message.reply_text(
        f"Replacement saved:\n{old_text}\n→\n{new_text}"
    )


@bot.on_message(filters.command("remove_replace") & filters.private)
async def remove_replace_command(_, message):
    parts = message.text.split(None, 1)
    user = await db.get_user(message.from_user.id)
    rules = dict(user.get("replace") or {})

    if len(parts) < 2:
        if not rules:
            await message.reply_text(
                "Koi replacement rule saved nahi hai."
            )
            return

        listing = "\n".join(
            f"{old} → {new}"
            for old, new in rules.items()
        )

        await message.reply_text(
            "Usage:\n/remove_replace old text\n\n"
            f"Current rules:\n{listing}"
        )
        return

    old_text = parts[1].strip()

    if old_text not in rules:
        await message.reply_text(
            "Yeh replacement rule nahi mila."
        )
        return

    rules.pop(old_text)

    await db.set_field(
        message.from_user.id,
        "replace",
        rules,
    )

    await message.reply_text(
        "Replacement rule remove ho gaya."
    )


@bot.on_message(filters.command("set_delete") & filters.private)
async def set_delete_command(_, message):
    parts = message.text.split(None, 1)

    if len(parts) < 2 or not parts[1].strip():
        await message.reply_text(
            "Usage:\n/set_delete text to remove"
        )
        return

    delete_text = parts[1].strip()
    user = await db.get_user(message.from_user.id)
    delete_words = list(user.get("delete_words") or [])

    if delete_text not in delete_words:
        delete_words.append(delete_text)

    await db.set_field(
        message.from_user.id,
        "delete_words",
        delete_words,
    )

    await message.reply_text(
        f"Caption deletion rule saved:\n{delete_text}"
    )


@bot.on_message(filters.command("remove_delete") & filters.private)
async def remove_delete_command(_, message):
    parts = message.text.split(None, 1)
    user = await db.get_user(message.from_user.id)
    delete_words = list(user.get("delete_words") or [])

    if len(parts) < 2:
        if not delete_words:
            await message.reply_text(
                "Koi deletion rule saved nahi hai."
            )
            return

        listing = "\n".join(delete_words)

        await message.reply_text(
            "Usage:\n/remove_delete text\n\n"
            f"Current rules:\n{listing}"
        )
        return

    delete_text = parts[1].strip()

    if delete_text not in delete_words:
        await message.reply_text(
            "Yeh deletion rule nahi mila."
        )
        return

    delete_words.remove(delete_text)

    await db.set_field(
        message.from_user.id,
        "delete_words",
        delete_words,
    )

    await message.reply_text(
        "Deletion rule remove ho gaya."
    )


@bot.on_message(filters.command("set_footer") & filters.private)
async def set_footer_command(_, message):
    parts = message.text.split(None, 1)

    if len(parts) < 2 or not parts[1].strip():
        await message.reply_text(
            "Usage:\n/set_footer Your footer text"
        )
        return

    footer = parts[1].strip()

    await db.set_field(
        message.from_user.id,
        "footer",
        footer,
    )

    await message.reply_text(
        "Caption footer save ho gaya."
    )


@bot.on_message(filters.command("remove_footer") & filters.private)
async def remove_footer_command(_, message):
    await db.set_field(
        message.from_user.id,
        "footer",
        None,
    )

    await message.reply_text(
        "Caption footer remove ho gaya."
    )


@bot.on_message(
    filters.command("reset_limit")
    & owner_filter()
)
async def reset_limit_command(_, message):
    if len(message.command) < 2:
        await message.reply_text(
            "Usage:\n/reset_limit USER_ID"
        )
        return

    try:
        uid = int(message.command[1])
    except ValueError:
        await message.reply_text(
            "User ID valid number hona chahiye."
        )
        return

    await db.reset_limit(uid)

    await message.reply_text(
        f"Daily limit reset: {uid}"
    )


@bot.on_message(
    filters.command("add")
    & owner_filter()
)
async def add_premium_command(_, message):
    if len(message.command) < 3:
        await message.reply_text(
            "Usage:\n/add USER_ID DAYS"
        )
        return

    try:
        uid = int(message.command[1])
        days = int(message.command[2])
    except ValueError:
        await message.reply_text(
            "User ID aur days valid numbers hone chahiye."
        )
        return

    if days <= 0:
        await message.reply_text(
            "Days zero se zyada hone chahiye."
        )
        return

    await db.add_premium(uid, days)

    await message.reply_text(
        f"{uid} ko {days} days premium mil gaya."
    )

    try:
        await bot.send_message(
            uid,
            f"Premium activated for {days} days.",
        )
    except Exception:
        pass


@bot.on_message(
    filters.command("rem")
    & owner_filter()
)
async def remove_premium_command(_, message):
    if len(message.command) < 2:
        await message.reply_text(
            "Usage:\n/rem USER_ID"
        )
        return

    try:
        uid = int(message.command[1])
    except ValueError:
        await message.reply_text(
            "User ID valid number hona chahiye."
        )
        return

    await db.remove_premium(uid)

    await message.reply_text(
        f"Premium removed: {uid}"
    )


@bot.on_message(
    filters.command("stats")
    & owner_filter()
)
async def stats_command(_, message):
    user_count = await db.total_users()

    await message.reply_text(
        f"Total users: {user_count}\n"
        f"Active batches: {len(ACTIVE)}"
    )


async def copy_single_message(
    source_chat,
    message_id,
    target_chat,
    settings,
):
    source_message = await userbot.get_messages(
        source_chat,
        message_id,
    )

    if (
        not source_message
        or source_message.empty
        or source_message.service
    ):
        return False

    original_text = ""

    if source_message.caption:
        original_text = source_message.caption.html
    elif source_message.text:
        original_text = source_message.text.html

    caption = build_caption(
        original_text,
        settings,
    )

    caption_above = bool(
        settings.get("caption_above", False)
    )

    if source_message.text and not source_message.media:
        await send_flood_safe(
            bot.send_message,
            target_chat,
            caption or source_message.text.html,
            disable_web_page_preview=True,
        )
        return True

    file_path = None

    try:
        file_path = await userbot.download_media(
            source_message,
            file_name=os.path.join(
                config.DOWNLOAD_DIR,
                f"{source_chat}_{message_id}_",
            ),
        )

        if not file_path:
            return False

        if source_message.video:
            await send_flood_safe(
                bot.send_video,
                target_chat,
                file_path,
                caption=caption or None,
                duration=source_message.video.duration,
                width=source_message.video.width,
                height=source_message.video.height,
                supports_streaming=True,
                show_caption_above_media=caption_above,
            )

        elif source_message.photo:
            await send_flood_safe(
                bot.send_photo,
                target_chat,
                file_path,
                caption=caption or None,
                show_caption_above_media=caption_above,
            )

        elif source_message.animation:
            await send_flood_safe(
                bot.send_animation,
                target_chat,
                file_path,
                caption=caption or None,
            )

        elif source_message.audio:
            await send_flood_safe(
                bot.send_audio,
                target_chat,
                file_path,
                caption=caption or None,
                duration=source_message.audio.duration,
                title=source_message.audio.title,
                performer=source_message.audio.performer,
            )

        elif source_message.voice:
            await send_flood_safe(
                bot.send_voice,
                target_chat,
                file_path,
                caption=caption or None,
            )

        elif source_message.video_note:
            await send_flood_safe(
                bot.send_video_note,
                target_chat,
                file_path,
            )

        elif source_message.sticker:
            await send_flood_safe(
                bot.send_sticker,
                target_chat,
                file_path,
            )

        else:
            await send_flood_safe(
                bot.send_document,
                target_chat,
                file_path,
                caption=caption or None,
                force_document=True,
            )

        return True

    finally:
        await safe_remove(file_path)


async def run_batch(
    request_message,
    source_chat,
    start_id,
    end_id,
):
    uid = request_message.from_user.id
    settings = await db.get_user(uid)

    target_chat = settings.get("target_chat") or uid
    premium = await db.is_premium(uid)

    batch_limit = (
        config.PREMIUM_BATCH_LIMIT
        if premium
        else config.FREE_BATCH_LIMIT
    )

    requested_total = end_id - start_id + 1

    if requested_total > batch_limit:
        end_id = start_id + batch_limit - 1
        requested_total = batch_limit

        await request_message.reply_text(
            f"Plan batch limit {batch_limit} posts hai.\n"
            f"Batch {start_id} se {end_id} tak chalega."
        )

    status_message = await request_message.reply_text(
        f"Batch {start_id}-{end_id}\nStarting..."
    )

    completed = 0
    skipped = 0
    failed = 0
    processed = 0
    stopped = False

    ACTIVE.add(uid)
    CANCEL.pop(uid, None)

    try:
        for message_id in range(start_id, end_id + 1):
            if CANCEL.get(uid):
                stopped = True
                break

            quota_available = await db.consume_quota(uid)

            if not quota_available:
                await request_message.reply_text(
                    "Aaj ka free quota khatam ho gaya."
                )
                break

            processed += 1

            try:
                async with GLOBAL_SEMAPHORE:
                    success = await copy_single_message(
                        source_chat,
                        message_id,
                        target_chat,
                        settings,
                    )

                if success:
                    completed += 1
                else:
                    skipped += 1

            except FloodWait as error:
                await asyncio.sleep(error.value + 2)

                try:
                    async with GLOBAL_SEMAPHORE:
                        success = await copy_single_message(
                            source_chat,
                            message_id,
                            target_chat,
                            settings,
                        )

                    if success:
                        completed += 1
                    else:
                        skipped += 1

                except Exception:
                    failed += 1

            except Exception as error:
                failed += 1

                logger.exception(
                    "Failed source=%s message=%s error=%s",
                    source_chat,
                    message_id,
                    error,
                )

            if processed % 5 == 0 or processed == requested_total:
                try:
                    await status_message.edit_text(
                        f"Batch {start_id}-{end_id}\n"
                        f"{progress_bar(processed, requested_total)} "
                        f"{processed}/{requested_total}\n"
                        f"Done: {completed}\n"
                        f"Skipped: {skipped}\n"
                        f"Failed: {failed}"
                    )
                except Exception:
                    pass

            await asyncio.sleep(config.DELAY)

    finally:
        ACTIVE.discard(uid)
        CANCEL.pop(uid, None)

        final_status = (
            "Stopped"
            if stopped
            else "Completed"
        )

        try:
            await status_message.edit_text(
                f"{final_status}\n"
                f"Done: {completed}\n"
                f"Skipped: {skipped}\n"
                f"Failed: {failed}"
            )
        except Exception:
            pass

        if config.LOG_CHANNEL:
            try:
                await bot.send_message(
                    config.LOG_CHANNEL,
                    f"Batch report\n"
                    f"User: {uid}\n"
                    f"Source: {source_chat}\n"
                    f"Range: {start_id}-{end_id}\n"
                    f"Done: {completed}\n"
                    f"Skipped: {skipped}\n"
                    f"Failed: {failed}",
                )
            except Exception:
                pass


@bot.on_message(
    filters.private
    & filters.text
    & ~filters.command(COMMANDS)
)
async def link_handler(_, message):
    parsed_link = parse_link(message.text)

    if not parsed_link:
        await message.reply_text(
            "Valid Telegram post link bhejein.\n\n"
            "Single:\n"
            "https://t.me/ChannelName/101\n\n"
            "Batch:\n"
            "https://t.me/ChannelName/101-110"
        )
        return

    uid = message.from_user.id

    if uid in ACTIVE:
        await message.reply_text(
            "Aapka ek batch pehle se chal raha hai. "
            "Use rokne ke liye /stop bhejein."
        )
        return

    source_chat, start_id, end_id = parsed_link

    if end_id < start_id:
        start_id, end_id = end_id, start_id

    asyncio.create_task(
        run_batch(
            message,
            source_chat,
            start_id,
            end_id,
        )
    )
