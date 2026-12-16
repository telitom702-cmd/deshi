from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient

from info import DATABASE_URI, DATABASE_NAME, CHANNEL_ID

mongo = AsyncIOMotorClient(DATABASE_URI, tz_aware=True)
db = mongo[DATABASE_NAME]

videos = db["videos"]        # প্রকাশিত ভিডিও
pending = db["pending"]      # চলমান /publish সেশন (restart-safe)
users = db["users"]          # ইউজার, রেফার ও মেয়াদ
downloads = db["downloads"]  # ডাউনলোড রেকর্ড
settings_col = db["settings"]

DEFAULT_SETTINGS = {
    "referral_enabled": False,
    "protect_content": False,
    "refer_required": 1,
    "validity_days": 30,
}


def utcnow():
    return datetime.now(timezone.utc)


async def get_settings():
    doc = await settings_col.find_one({"_id": "main"}) or {}
    settings = dict(DEFAULT_SETTINGS)
    settings.update({k: v for k, v in doc.items() if k != "_id"})
    return settings


async def update_setting(key, value):
    await settings_col.update_one(
        {"_id": "main"}, {"$set": {key: value}}, upsert=True
    )


async def get_channel_id():
    settings = await get_settings()
    return settings.get("channel_id") or CHANNEL_ID or None
