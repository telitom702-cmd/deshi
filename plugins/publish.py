import asyncio
import logging
import os
import secrets
import shutil

from pymongo import ReturnDocument
from pyrogram import Client, filters
from pyrogram.enums import ChatType
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto

from database import pending, videos, utcnow, get_channel_id
from info import ADMINS, GROUP_ID

LOGGER = logging.getLogger(__name__)

TMP_ROOT = "/tmp/dreamzbotz"
SHOT_POSITIONS = (0.10, 0.50, 0.90)

CHOICE_OPTIONS = [("yes", "✅ Yes"), ("no", "✋ No"), ("cancel", "🚫 Cancel")]
MODE_OPTIONS = [("auto", "🤖 স্বয়ংক্রিয়"), ("manual", "📷 নিজে আপলোড")]


def _keyboard(vid, options):
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(label, callback_data=f"pub|{vid}|{key}") for key, label in options]]
    )


async def _new_video_id():
    while True:
        vid = secrets.token_hex(4).upper()
        if not await videos.find_one({"_id": vid}) and not await pending.find_one({"_id": vid}):
            return vid


@Client.on_message(filters.command("publish") & filters.group & filters.user(ADMINS))
async def publish_video(client, message):
    if GROUP_ID and message.chat.id != GROUP_ID:
        return

    reply = message.reply_to_message
    if not reply:
        return await message.reply_text(
            "একটি Channel video forward করে সেটির reply দিয়ে /publish লিখুন।"
        )

    source = getattr(reply, "forward_from_chat", None)
    source_id = getattr(reply, "forward_from_message_id", None)
    if not source or not source_id:
        return await message.reply_text(
            "Original channel তথ্য পাওয়া যায়নি। Forwarded message-এ "
            "forward source hidden থাকা যাবে না।"
        )
    if source.type != ChatType.CHANNEL:
        return await message.reply_text("শুধু Channel-এর forwarded video গ্রহণযোগ্য।")
    channel_id = await get_channel_id()
    if not channel_id:
        return await message.reply_text(
            "আগে ফাইল চ্যানেল সেট করুন।\nবটের private chat-এ চ্যানেল থেকে একটি message forward করুন।"
        )
    if source.id != channel_id:
        return await message.reply_text("এটি নির্ধারিত ফাইল চ্যানেলের ভিডিও নয়।")

    media = reply.video or reply.document
    if not media:
        return await message.reply_text("Forward করা message-এ video থাকতে হবে।")

    vid = await _new_video_id()
    file_name = getattr(media, "file_name", None) or "Video"

    await pending.insert_one({
        "_id": vid,
        "admin_id": message.from_user.id,
        "chat_id": message.chat.id,
        "stage": "choose",
        "photos": [],
        "channel_id": source.id,
        "message_id": source_id,
        "file_name": file_name,
        "file_size": getattr(media, "file_size", 0),
        "created_at": utcnow(),
    })

    await message.reply_text(
        f"🎬 {file_name}\n🆔 Video ID: `{vid}`\n\n"
        "স্ক্রিনশট দেবেন?\n"
        "✅ Yes: স্বয়ংক্রিয় বা নিজে আপলোড\n"
        "✋ No: নিজে ৩টি ছবি আপলোড\n"
        "🚫 Cancel: এই ভিডিও পোস্ট হবে না",
        reply_markup=_keyboard(vid, CHOICE_OPTIONS),
    )


@Client.on_callback_query(filters.regex(r"^pub\|") & filters.user(ADMINS))
async def publish_callback(client, cq):
    _, vid, action = cq.data.split("|")
    session = await pending.find_one({"_id": vid})
    if not session or session["admin_id"] != cq.from_user.id:
        return await cq.answer("এই সেশনটি আর সক্রিয় নেই।", show_alert=True)

    if action == "cancel":
        await pending.delete_one({"_id": vid})
        return await cq.message.edit_text("🚫 বাতিল করা হয়েছে। এই ভিডিও পোস্ট হবে না।")

    if action == "yes":
        moved = await pending.find_one_and_update(
            {"_id": vid, "stage": "choose"}, {"$set": {"stage": "mode"}}
        )
        if not moved:
            return await cq.answer("ইতিমধ্যে নির্বাচন করা হয়েছে।")
        return await cq.message.edit_text(
            f"🎬 {session['file_name']}\n🆔 Video ID: `{vid}`\n\nস্ক্রিনশট কীভাবে হবে?",
            reply_markup=_keyboard(vid, MODE_OPTIONS),
        )

    if action in ("no", "manual"):
        moved = await pending.find_one_and_update(
            {"_id": vid, "stage": {"$in": ["choose", "mode"]}},
            {"$set": {"stage": "photos", "photos": []}},
        )
        if not moved:
            return await cq.answer("ইতিমধ্যে নির্বাচন করা হয়েছে।")
        return await cq.message.edit_text(
            f"📷 এই গ্রুপে ৩টি ছবি পাঠান।\n🆔 Video ID: `{vid}`\n"
            "ছবি পাওয়া গেলে ভিডিও পোস্ট হয়ে যাবে।"
        )

    if action == "auto":
        claimed = await pending.find_one_and_update(
            {"_id": vid, "stage": "mode"},
            {"$set": {"stage": "posting"}},
            return_document=ReturnDocument.AFTER,
        )
        if not claimed:
            return await cq.answer("ইতিমধ্যে নির্বাচন করা হয়েছে।")

        await cq.message.edit_text("⏳ স্ক্রিনশট তৈরি হচ্ছে...")
        try:
            shots, work_dir = await capture_frames(client, claimed)
        except Exception:
            LOGGER.exception("Auto screenshot failed for %s", vid)
            await pending.update_one(
                {"_id": vid}, {"$set": {"stage": "photos", "photos": []}}
            )
            return await cq.message.edit_text(
                "❌ স্বয়ংক্রিয় স্ক্রিনশট হয়নি। এখন ৩টি ছবি এই গ্রুপে পাঠান।\n"
                f"🆔 Video ID: `{vid}`"
            )

        await post_video(client, claimed, shots, cq.message, work_dir)
        return

    await cq.answer()


async def capture_frames(client, session):
    """Channel message থেকে ভিডিও নিয়ে ১০%, ৫০%, ৯০% জায়গার ছবি তোলে।"""
    msg = await client.get_messages(session["channel_id"], session["message_id"])
    video = msg.video
    if not video or not video.duration:
        raise RuntimeError("Channel message-এ video বা duration পাওয়া যায়নি।")

    work_dir = os.path.join(TMP_ROOT, session["_id"])
    os.makedirs(work_dir, exist_ok=True)

    src = await client.download_media(msg, file_name=os.path.join(work_dir, "source.mp4"))
    if not src:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise RuntimeError("ভিডিও ডাউনলোড ব্যর্থ হয়েছে।")

    shots = []
    try:
        for i, pct in enumerate(SHOT_POSITIONS, start=1):
            out = os.path.join(work_dir, f"shot{i}.jpg")
            seek = max(video.duration * pct, 0)
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{seek:.2f}", "-i", src,
                "-frames:v", "1", "-q:v", "2", out,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
            if proc.returncode != 0 or not os.path.exists(out):
                raise RuntimeError("ffmpeg ছবি তৈরি করতে পারেনি।")
            shots.append(out)
    except Exception:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise

    os.remove(src)
    return shots, work_dir


async def post_video(client, session, photos, status_message, work_dir=None):
    """ছবির album + Video ID + Download বাটন গ্রুপে পাঠায়, তারপর ভিডিও রেকর্ড করে।"""
    vid = session["_id"]
    group_id = GROUP_ID or session["chat_id"]
    try:
        media = [
            InputMediaPhoto(photos[0], caption=session["file_name"]),
            InputMediaPhoto(photos[1]),
            InputMediaPhoto(photos[2]),
        ]
        album = await client.send_media_group(group_id, media)

        me = await client.get_me()
        link = f"https://t.me/{me.username}?start={vid}"
        await client.send_message(
            group_id,
            f"🆔 Video ID: `{vid}`\nনিচের বাটনে চেপে ভিডিও নিন।",
            reply_to_message_id=album[0].id,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("📥 Download Video", url=link)]]
            ),
        )

        await videos.insert_one({
            "_id": vid,
            "channel_id": session["channel_id"],
            "message_id": session["message_id"],
            "file_name": session["file_name"],
            "file_size": session.get("file_size", 0),
            "created_at": utcnow(),
        })
        await pending.delete_one({"_id": vid})
        await status_message.edit_text(f"✅ Group-এ পোস্ট হয়েছে।\n🆔 Video ID: `{vid}`")
    except Exception:
        LOGGER.exception("Posting failed for %s", vid)
        await pending.update_one(
            {"_id": vid}, {"$set": {"stage": "photos", "photos": []}}
        )
        await status_message.edit_text(
            "❌ Group-এ পোস্ট করা যায়নি। Bot permission ও log পরীক্ষা করুন।"
        )
    finally:
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)


@Client.on_message(filters.group & filters.photo & filters.user(ADMINS))
async def collect_photos(client, message):
    if GROUP_ID and message.chat.id != GROUP_ID:
        return

    session = await pending.find_one(
        {"admin_id": message.from_user.id, "stage": "photos"},
        sort=[("created_at", -1)],
    )
    if not session:
        return

    vid = session["_id"]
    updated = await pending.find_one_and_update(
        {"_id": vid, "stage": "photos"},
        {"$push": {"photos": message.photo.file_id}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        return

    count = len(updated["photos"])
    if count < 3:
        return await message.reply_text(f"📷 ছবি {count}/3 পাওয়া গেছে।")

    claimed = await pending.find_one_and_update(
        {"_id": vid, "stage": "photos"},
        {"$set": {"stage": "posting"}},
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        return

    status = await message.reply_text("⏳ পোস্ট করা হচ্ছে...")
    await post_video(client, claimed, claimed["photos"], status)
