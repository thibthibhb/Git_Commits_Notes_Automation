"""
Simple configuration management using .env file
"""
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Force load .env file
load_dotenv(override=True)


class Config(BaseSettings):
    """Main configuration loaded from .env file"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI settings
    openai_api_key: str = Field(..., description="OpenAI API key")
    openai_base_url: str | None = Field(
        default=None,
        description="Custom OpenAI-compatible base URL (e.g., Neural Concept AI Gateway)"
    )
    openai_model: str = Field(default="gpt-3.5-turbo", description="OpenAI model")
    openai_temperature: float = Field(default=0.3, ge=0.0, le=2.0)

    # GitHub settings
    github_token: str = Field(..., description="GitHub PAT")
    github_api_url: str = Field(default="https://api.github.com")

    # Output settings
    output_dir: Path = Field(default=Path("./output"))


def load_config() -> Config:
    """Load configuration from .env file"""
    return Config()
