from os import environ

SESSION = environ.get("SESSION", "DreamZBotz")
API_ID = int(environ.get("API_ID", "24776633"))
API_HASH = environ.get("API_HASH", "57b1f632044b4e718f5dce004a988d69'")
BOT_TOKEN = environ.get("BOT_TOKEN", "")

ADMINS = [
    int(x)
    for x in environ.get("ADMINS", "5828992083").replace(",", " ").split()
    if x.isdigit()
]

DATABASE_URI = environ.get("DATABASE_URI", "")
DATABASE_NAME = environ.get("DATABASE_NAME", "DreamZBotzDB")

GROUP_ID = int(environ.get("GROUP_ID", "-1003916621020"))
CHANNEL_ID = int(environ.get("CHANNEL_ID", "-1006048691845"))
BIN_CHANNEL_ID = int(environ.get("BIN_CHANNEL_ID", "-1005979584417"))
PORT = int(environ.get("PORT", "8080"))
