import os
import re


PUBLIC_LINK_PATTERN = re.compile(
    r"(?:https?://)?t\.me/"
    r"([A-Za-z][A-Za-z0-9_]{3,})/"
    r"(\d+)"
    r"(?:-(\d+))?"
    r"(?:\?.*)?$",
    re.IGNORECASE,
)


PRIVATE_LINK_PATTERN = re.compile(
    r"(?:https?://)?t\.me/c/"
    r"(\d+)/"
    r"(\d+)"
    r"(?:-(\d+))?"
    r"(?:\?.*)?$",
    re.IGNORECASE,
)


def parse_link(text: str):
    text = text.strip()

    private_match = PRIVATE_LINK_PATTERN.search(text)

    if private_match:
        internal_id = private_match.group(1)
        start_id = int(private_match.group(2))
        end_id = (
            int(private_match.group(3))
            if private_match.group(3)
            else start_id
        )

        chat_id = int(f"-100{internal_id}")

        return chat_id, start_id, end_id

    public_match = PUBLIC_LINK_PATTERN.search(text)

    if public_match:
        username = public_match.group(1)
        start_id = int(public_match.group(2))
        end_id = (
            int(public_match.group(3))
            if public_match.group(3)
            else start_id
        )

        return username, start_id, end_id

    return None


def build_caption(text: str, settings: dict) -> str:
    result = text or ""

    for delete_text in settings.get("delete_words", []):
        result = result.replace(delete_text, "")

    replace_rules = settings.get("replace") or {}

    for old_text, new_text in replace_rules.items():
        result = result.replace(old_text, new_text)

    clean_lines = []

    for line in result.splitlines():
        clean_lines.append(line.rstrip())

    result = "\n".join(clean_lines).strip()

    footer = settings.get("footer")

    if footer:
        if result:
            result = f"{result}\n\n{footer}"
        else:
            result = footer

    return result[:1024]


def progress_bar(done: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "░" * width

    filled = int(width * done / total)
    filled = max(0, min(width, filled))

    return "█" * filled + "░" * (width - filled)


async def safe_remove(path):
    if not path:
        return

    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
