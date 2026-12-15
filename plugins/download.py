import html
import logging
from datetime import timedelta
from urllib.parse import quote

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus, ParseMode
from pyrogram.errors import UserNotParticipant
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database import downloads, get_settings, users, utcnow, videos
from info import ADMINS, BIN_CHANNEL_ID, GROUP_ID

LOGGER = logging.getLogger(__name__)

MEMBER_STATUSES = {
    ChatMemberStatus.OWNER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.RESTRICTED,
}


def full_name(user):
    return " ".join(filter(None, [user.first_name, user.last_name])) or "Unknown"


async def is_group_member(client, user_id):
    if not GROUP_ID:
        return False
    try:
        member = await client.get_chat_member(GROUP_ID, user_id)
        return member.status in MEMBER_STATUSES
    except UserNotParticipant:
        return False
    except Exception:
        # যাচাই করা না গেলে রেফার গণনা না করাই নিরাপদ
        LOGGER.exception("Group membership check failed for %s", user_id)
        return True


async def has_active_access(user_id):
    doc = await users.find_one({"_id": user_id}) or {}
    until = doc.get("access_until")
    return bool(until and until > utcnow())


@Client.on_message(filters.private & filters.command("start"))
async def start_handler(client, message):
    user = message.from_user
    if user is None or user.is_bot:
        return

    result = await users.update_one(
        {"_id": user.id},
        {"$setOnInsert": {
            "joined_at": utcnow(),
            "pending_refs": 0,
            "access_until": None,
            "referred_by": None,
        }},
        upsert=True,
    )
    is_new = result.upserted_id is not None

    arg = message.command[1].strip() if len(message.command) > 1 else ""
    if not arg:
        return await message.reply_text(
            "স্বাগতম!\nGroup-এর Download বাটন ব্যবহার করে ভিডিও নিতে পারবেন।"
        )

    if arg.startswith("REF_"):
        return await handle_referral(client, message, arg[4:], is_new)

    await deliver_video(client, message, arg.upper())


async def handle_referral(client, message, raw_ref, is_new):
    user = message.from_user
    settings = await get_settings()

    if not settings["referral_enabled"]:
        return await message.reply_text(
            "এখন রেফার সিস্টেম বন্ধ আছে। Group-এর Download বাটন ব্যবহার করুন।"
        )
    if not raw_ref.isdigit():
        return await message.reply_text("❌ রেফার লিংকটি সঠিক নয়।")

    referrer_id = int(raw_ref)
    if not is_new or referrer_id == user.id:
        return await message.reply_text(
            "👋 স্বাগতম! এই লিংক দিয়ে শুধু নতুন ইউজারের রেফার গণনা হয়।"
        )

    if await is_group_member(client, user.id):
        return await message.reply_text(
            "👋 আপনি আগে থেকেই গ্রুপের সদস্য, তাই এই রেফার গণনা হবে না।"
        )

    referrer = await users.find_one({"_id": referrer_id})
    if referrer is None:
        return await message.reply_text("❌ রেফারকারী ইউজার পাওয়া যায়নি।")

    await users.update_one({"_id": user.id}, {"$set": {"referred_by": referrer_id}})
    await users.update_one({"_id": referrer_id}, {"$inc": {"pending_refs": 1}})
    referrer = await users.find_one({"_id": referrer_id})

    required = settings["refer_required"]
    validity = settings["validity_days"]
    count = referrer.get("pending_refs", 0)

    if count >= required:
        now = utcnow()
        current = referrer.get("access_until")
        base = current if current and current > now else now
        until = base + timedelta(days=validity)
        await users.update_one(
            {"_id": referrer_id},
            {"$inc": {"pending_refs": -required}, "$set": {"access_until": until}},
        )
        note = f"🎉 রেফার সম্পন্ন! {validity} দিনের জন্য সব ভিডিও আনলক হয়েছে।"
    else:
        note = f"👥 নতুন রেফার যোগ হয়েছে: {count}/{required}"

    try:
        await client.send_message(referrer_id, note)
    except Exception:
        LOGGER.info("Could not notify referrer %s", referrer_id)

    await message.reply_text("✅ আপনার রেফার গণনা হয়েছে। ধন্যবাদ!")


async def deliver_video(client, message, video_id):
    user = message.from_user
    settings = await get_settings()

    if settings["referral_enabled"] and user.id not in ADMINS:
        if not await has_active_access(user.id):
            return await send_referral_prompt(client, message, settings)

    video = await videos.find_one({"_id": video_id})
    if not video:
        return await message.reply_text("❌ Video ID পাওয়া যায়নি।")

    status = await message.reply_text("⏳ ভিডিও পাঠানো হচ্ছে...")
    try:
        await client.copy_message(
            chat_id=message.chat.id,
            from_chat_id=video["channel_id"],
            message_id=video["message_id"],
            protect_content=settings["protect_content"],
        )
        await status.delete()
    except Exception:
        LOGGER.exception("Video delivery failed for ID %s", video_id)
        return await status.edit_text(
            "❌ ভিডিও পাঠানো যায়নি। Channel permission ও message ID পরীক্ষা করুন।"
        )

    await downloads.insert_one({
        "video_id": video_id,
        "user_id": user.id,
        "name": full_name(user),
        "username": user.username,
        "downloaded_at": utcnow(),
    })

    if BIN_CHANNEL_ID:
        await send_to_bin(client, video_id, video, user)


async def send_referral_prompt(client, message, settings):
    user_id = message.from_user.id
    doc = await users.find_one({"_id": user_id}) or {}
    me = await client.get_me()

    link = f"https://t.me/{me.username}?start=REF_{user_id}"
    share_url = (
        "https://t.me/share/url?url=" + quote(link)
        + "&text=" + quote("এই বট থেকে ভিডিও নিন")
    )
    text = (
        "🔒 ভিডিও পেতে আগে রেফার প্রয়োজন।\n\n"
        f"👥 রেফার: {doc.get('pending_refs', 0)}/{settings['refer_required']}\n\n"
        "আপনার রেফার লিংক:\n"
        f"`{link}`\n\n"
        "এই লিংকে যে নতুন ব্যক্তি বটে Start দেবে এবং গ্রুপে আগে ছিল না, সে রেফার হিসেবে গণ্য হবে।"
    )
    await message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("📤 বন্ধুকে পাঠান", url=share_url)]]
        ),
        disable_web_page_preview=True,
    )


async def send_to_bin(client, video_id, video, user):
    try:
        copied = await client.copy_message(
            chat_id=BIN_CHANNEL_ID,
            from_chat_id=video["channel_id"],
            message_id=video["message_id"],
        )
        username = f"@{user.username}" if user.username else "নেই"
        await client.send_message(
            chat_id=BIN_CHANNEL_ID,
            text=(
                "👤 নতুন ডাউনলোড\n"
                f"🎬 Video ID: <code>{video_id}</code>\n"
                f"🆔 User ID: <code>{user.id}</code>\n"
                f"📛 Name: {html.escape(full_name(user))}\n"
                f"🔗 Username: {html.escape(username)}"
            ),
            reply_to_message_id=copied.id,
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        LOGGER.exception("Bin channel logging failed for ID %s", video_id)


@Client.on_message(filters.command("videocount") & filters.private & filters.user(ADMINS))
async def video_count(client, message):
    count = await videos.count_documents({})
    await message.reply_text(f"🎬 মোট সংরক্ষিত Video ID: {count}")
