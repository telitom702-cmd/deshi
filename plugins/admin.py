from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database import get_settings, update_setting
from info import ADMINS


def _on_off(flag):
    return "ON ✅" if flag else "OFF ❌"


async def settings_panel():
    s = await get_settings()
    text = (
        "⚙️ সেটিংস\n\n"
        f"🔗 রেফার সিস্টেম: {_on_off(s['referral_enabled'])}\n"
        f"🔒 PROTECT_CONTENT: {_on_off(s['protect_content'])}\n"
        f"👥 প্রতি ভিডিওতে প্রয়োজনীয় রেফার: {s['refer_required']}  (/setrefer N)\n"
        f"📅 রেফারের মেয়াদ: {s['validity_days']} দিন  (/setvalidity N)"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"রেফার: {_on_off(s['referral_enabled'])}", callback_data="set|ref")],
        [InlineKeyboardButton(f"PROTECT: {_on_off(s['protect_content'])}", callback_data="set|prot")],
    ])
    return text, keyboard


@Client.on_message(filters.command("settings") & filters.private & filters.user(ADMINS))
async def settings_cmd(client, message):
    text, keyboard = await settings_panel()
    await message.reply_text(text, reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^set\|") & filters.user(ADMINS))
async def settings_callback(client, cq):
    action = cq.data.split("|")[1]
    s = await get_settings()

    if action == "ref":
        await update_setting("referral_enabled", not s["referral_enabled"])
    elif action == "prot":
        await update_setting("protect_content", not s["protect_content"])
    else:
        return await cq.answer()

    text, keyboard = await settings_panel()
    await cq.message.edit_text(text, reply_markup=keyboard)
    await cq.answer("আপডেট হয়েছে")


@Client.on_message(
    filters.command(["setrefer", "setvalidity"]) & filters.private & filters.user(ADMINS)
)
async def set_number(client, message):
    cmd = message.command[0]
    usage = "ব্যবহার: /setrefer 2   অথবা   /setvalidity 30"
    if len(message.command) < 2 or not message.command[1].isdigit() or int(message.command[1]) < 1:
        return await message.reply_text(usage)

    value = int(message.command[1])
    if cmd == "setrefer":
        await update_setting("refer_required", value)
        await message.reply_text(f"✅ প্রতি ভিডিওতে প্রয়োজনীয় রেফার: {value}")
    else:
        await update_setting("validity_days", value)
        await message.reply_text(f"✅ রেফারের মেয়াদ: {value} দিন")
