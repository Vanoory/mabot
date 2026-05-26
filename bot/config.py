import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    telegram_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", ""))
    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    webapp_url: str = field(default_factory=lambda: os.getenv("WEBAPP_URL", ""))
    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", "data/bot.db"))
    groq_model: str = "llama-3.1-8b-instant"
    default_timezone: str = "Europe/Moscow"
    charts_dir: str = "data/charts"


config = Config()
