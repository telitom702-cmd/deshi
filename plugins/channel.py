from pyrogram import Client, filters
from pyrogram.enums import ChatType

from database import get_channel_id, update_setting
from info import ADMINS


@Client.on_message(filters.private & filters.user(ADMINS) & filters.forwarded)
async def save_channel(client, message):
    origin = message.forward_from_chat
    if not origin or origin.type != ChatType.CHANNEL:
        return await message.reply_text(
            "❌ শুধু Channel থেকে forward করা message গ্রহণযোগ্য।\n"
            "Forward source hidden থাকলে কাজ করবে না।"
        )

    await update_setting("channel_id", origin.id)
    await message.reply_text(
        f"✅ ফাইল চ্যানেল সেভ হয়েছে।\n📛 {origin.title}\n🆔 `{origin.id}`"
    )


@Client.on_message(filters.command("channel") & filters.private & filters.user(ADMINS))
async def show_channel(client, message):
    channel_id = await get_channel_id()
    if not channel_id:
        return await message.reply_text(
            "এখনো ফাইল চ্যানেল সেট করা হয়নি।\nChannel থেকে একটি message forward করুন।"
        )
    await message.reply_text(f"📂 বর্তমান ফাইল চ্যানেল: `{channel_id}`")
