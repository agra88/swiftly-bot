import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_TELEGRAM_IDS = [
    int(x.strip())
    for x in os.getenv("ADMIN_TELEGRAM_IDS", "").split(",")
    if x.strip()
]
GOOGLE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_DRIVE_ROOT_FOLDER_ID = os.getenv("GOOGLE_DRIVE_ROOT_FOLDER_ID")
DATABASE_PATH = os.getenv("DATABASE_PATH", "swiftly.db")

PHASES = {
    1: "Phase 1 · Discovery",
    2: "Phase 2 · Performance",
    3: "Phase 3 · Creative",
    4: "Phase 4 · Growth",
    5: "Phase 5 · Website",
    0: "Closing Documents",
}

PHASE_EMOJIS = {
    1: "🔍", 2: "📊", 3: "🎨", 4: "🚀", 5: "💻", 0: "📋"
}
