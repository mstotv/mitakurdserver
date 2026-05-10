import os
from dotenv import load_dotenv
import urllib.parse
import logging

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", 0))
CHANNEL_ID = os.getenv("CHANNEL_ID")
CHANNEL_LINK = os.getenv("CHANNEL_LINK")

COOLIFY_URL = os.getenv("COOLIFY_URL", "https://app.coolify.io").rstrip("/")
COOLIFY_API_KEY = os.getenv("COOLIFY_API_KEY")
COOLIFY_TEAM_ID = os.getenv("COOLIFY_TEAM_ID")

DATABASE_URL = os.getenv("DATABASE_URL")

def get_db_params():
    # Clean the URL from any invisible characters
    clean_url = DATABASE_URL.strip()
    url = urllib.parse.urlparse(clean_url)
    
    params = {
        "user": url.username,
        "password": urllib.parse.unquote(url.password) if url.password else None,
        "database": url.path[1:],
        "host": url.hostname,
        "port": url.port
    }
    return params
