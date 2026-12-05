from pyrogram import Client


print(
    "Dedicated Telegram account use karein.\n"
    "Session string kisi ke saath share mat karein.\n"
)


api_id = int(input("API_ID: ").strip())
api_hash = input("API_HASH: ").strip()


with Client(
    name="session_generator",
    api_id=api_id,
    api_hash=api_hash,
    in_memory=True,
) as app:
    session_string = app.export_session_string()

    print("\nSESSION_STRING:\n")
    print(session_string)
    print("\nIs value ko secure environment variable mein save karein.")
