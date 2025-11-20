"""
LLM client for commit classification using OpenAI or OpenAI-compatible APIs

Supports Neural Concept AI Gateway: Set OPENAI_BASE_URL=https://ai-gateway.neuralconcept.com/
Available models: azure-oai-gpt-4.1, bedrock-claude-sonnet-4
"""
import json
from openai import AsyncOpenAI
from foundation.config import Config
from foundation.models import ChangeType, ClassificationResult


class LLMClient:
    """OpenAI-compatible LLM client supporting custom base URLs"""

    def __init__(self, config: Config):
        self.config = config

        # Support custom base URL for Neural Concept gateway or standard OpenAI
        client_kwargs = {"api_key": config.openai_api_key}
        if config.openai_base_url:
            client_kwargs["base_url"] = config.openai_base_url

        self.client = AsyncOpenAI(**client_kwargs)
        self.model = config.openai_model
        self.temperature = config.openai_temperature

    async def classify_commit(
        self,
        commit_message: str,
        commit_files: list[str],
    ) -> ClassificationResult:
        """Classify commit and return classification result with confidence."""
        prompt = self._build_classification_prompt(commit_message, commit_files)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a commit classifier. Respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=self.temperature,
            max_tokens=500,
        )

        content = response.choices[0].message.content
        return self._parse_response(content)

    def _strip_markdown_fences(self, text: str) -> str:
        """Strip markdown code fences from LLM response."""
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

    def _build_classification_prompt(
        self,
        commit_message: str,
        commit_files: list[str],
    ) -> str:
        """Build classification prompt"""
        files_str = "\n".join(f"  - {f}" for f in commit_files[:10])
        if len(commit_files) > 10:
            files_str += f"\n  ... and {len(commit_files) - 10} more files"

        return f"""Classify this commit into one category:
- "feature": New capabilities for users
- "bug_fix": Fixes to existing functionality
- "internal": Refactoring, tests, docs (NOT user-facing)

COMMIT MESSAGE:
{commit_message}

FILES CHANGED:
{files_str}

Respond with JSON:
{{
  "change_type": "feature" | "bug_fix" | "internal",
  "confidence": 0.85,
  "reasoning": "Brief explanation"
}}

Respond ONLY with valid JSON."""

    def _parse_response(self, response: str) -> ClassificationResult:
        """Parse LLM JSON response"""
        response = self._strip_markdown_fences(response)

        try:
            data = json.loads(response)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned invalid JSON: {response[:100]}...") from e

        # Map to ChangeType enum
        try:
            change_type = ChangeType(data["change_type"])
        except (ValueError, KeyError):
            change_type = ChangeType.UNKNOWN

        confidence = float(data.get("confidence", 0.5))
        confidence = max(0.0, min(1.0, confidence))  # Clamp to [0, 1]

        return ClassificationResult(
            change_type=change_type,
            confidence=confidence,
            reasoning=data.get("reasoning", "No reasoning provided"),
            model_used=self.model,
        )

    async def generate_release_note(
        self,
        commit_message: str,
        change_type: ChangeType,
    ) -> dict[str, str]:
        """Generate user-facing title and description from commit message."""
        prompt = f"""Generate user-facing release note from this commit.

COMMIT: {commit_message}
CATEGORY: {change_type.value}

Write for non-technical users. Explain what changed for them, not how.

Respond with JSON:
{{
  "title": "Brief title (5-10 words)",
  "description": "User-focused description (1-2 sentences)"
}}

Respond ONLY with valid JSON."""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a technical writer. Respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=self.temperature,
            max_tokens=500,
        )

        content = response.choices[0].message.content
        content = self._strip_markdown_fences(content)

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned invalid JSON for release note generation: {content[:100]}...") from e

        return {
            "title": data["title"].strip(),
            "description": data["description"].strip(),
        }
