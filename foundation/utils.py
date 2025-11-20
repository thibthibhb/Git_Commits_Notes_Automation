"""
Simple utilities for logging and setup
"""
import logging
from functools import wraps
import asyncio
from openai import AsyncOpenAI


def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    """Setup basic logger with specified level."""
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def retry_on_error(max_attempts: int = 3, delay: float = 1.0):
    """Retry decorator for async functions with linear backoff."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(delay * (attempt + 1))
                    continue
            raise last_error
        return wrapper
    return decorator


async def translate_text(title: str, description: str, target_language: str, config) -> tuple[str, str]:
    """Translate title and description to target language using OpenAI API."""
    languages = {"fr": "French", "es": "Spanish", "de": "German", "it": "Italian", "pt": "Portuguese"}  # → Language name mapping
    language_name = languages.get(target_language, target_language)

    # Support custom base URL for Neural Concept gateway
    client_kwargs = {"api_key": config.openai_api_key}
    if config.openai_base_url:
        client_kwargs["base_url"] = config.openai_base_url
    client = AsyncOpenAI(**client_kwargs)

    system_prompt = f"""You are a professional technical translator specializing in software documentation.
Translate release notes to {language_name} for end users.

Rules:
- Keep technical terms in English if commonly used (e.g., API, OAuth, database)
- Use natural, native {language_name} phrasing
- Maintain the same tone (professional, user-friendly)
- Preserve formatting and structure"""

    user_prompt = f"""Translate this software release note to {language_name}:

Title: {title}
Description: {description}

Reply ONLY with:
TITLE: [translated title]
DESCRIPTION: [translated description]"""

    try:
        response = await client.chat.completions.create(
            model=config.openai_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=500,
        )

        text = response.choices[0].message.content.strip()
        lines = text.split("\n")

        translated_title = title
        translated_description = description

        for line in lines:
            if line.startswith("TITLE:"):
                translated_title = line.replace("TITLE:", "").strip()
            elif line.startswith("DESCRIPTION:"):
                translated_description = line.replace("DESCRIPTION:", "").strip()

        return translated_title, translated_description
    except Exception as e:
        logging.error(f"Translation failed: {e}")
        return title, description  # Return original on error
