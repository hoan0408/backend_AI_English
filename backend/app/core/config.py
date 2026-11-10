import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI English Learning Core API"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DB_HOST: str = "mysql-d043ebd-learningenglish.e.aivencloud.com"
    DB_PORT: int = 11727
    DB_USER: str = "avnadmin"
    DB_PASSWORD: str = ""
    DB_NAME: str = "learningenglish"
    DB_SSL_MODE: str = "REQUIRED"
    
    # Security
    SECRET_KEY: str = "super_secret_jwt_key_learning_english_2026_change_in_prod"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    # LLM & GPU Worker
    GROQ_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    WHISPER_COLAB_URL: str = ""  # URL máy chủ Colab GPU (ví dụ: https://...trycloudflare.com)

    # LiveKit Cloud
    LIVEKIT_URL: str = "wss://englishproject-9ptserzp.livekit.cloud"
    LIVEKIT_API_KEY: str = "APIB3kJyCDRpjuh"
    LIVEKIT_API_SECRET: str = "WBK6ArvAH4JeDCrlwnensFbNC5PecKf3BhrXG3qeuWIH"


    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        return (
            f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@"
            f"{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()


