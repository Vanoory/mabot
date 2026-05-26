from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str = Field(default="", alias="BOT_TOKEN")
    public_base_url: str = Field(default="http://localhost:8000", alias="PUBLIC_BASE_URL")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default="llama-3.1-8b-instant", alias="GROQ_MODEL")
    database_url: str = Field(default="sqlite+aiosqlite:///./data/mabot.db", alias="DATABASE_URL")
    default_timezone: str = Field(default="Europe/Moscow", alias="DEFAULT_TIMEZONE")
    binance_base_url: str = Field(
        default="https://data-api.binance.vision",
        alias="BINANCE_BASE_URL",
    )
    default_symbol: str = Field(default="BTCUSDT", alias="DEFAULT_SYMBOL")
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def mini_app_url(self) -> str:
        return f"{self.public_base_url.rstrip('/')}/app"


@lru_cache
def get_settings() -> Settings:
    return Settings()
