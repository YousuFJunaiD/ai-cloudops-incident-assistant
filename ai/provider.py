"""Optional OpenAI cloud adapter. No tools or execution capabilities."""

import json

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from pydantic import ValidationError

from ai.errors import ProviderError
from ai.prompts import SYSTEM_PROMPT
from config import Settings
from models.incident import IncidentAnalysis, Source


class OpenAIProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def analyze(self, raw_log: str, source: Source | None) -> IncidentAnalysis:
        try:
            # Explicit endpoint prevents unrelated OPENAI_BASE_URL settings routing logs elsewhere.
            # No automatic retries: one user submission means at most one billed request.
            with OpenAI(
                api_key=self.settings.api_key.get_secret_value(),
                base_url="https://api.openai.com/v1",
                timeout=self.settings.timeout_seconds,
                max_retries=0,
            ) as client:
                response = client.responses.parse(
                    model=self.settings.model,
                    input=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": json.dumps({"source": source.value if source else None, "log": raw_log})},
                    ],
                    text_format=IncidentAnalysis,
                    max_output_tokens=self.settings.max_output_tokens,
                    store=False,
                )
        except AuthenticationError:
            raise ProviderError("OpenAI rejected the API credentials. Check your local key and account access.") from None
        except RateLimitError:
            raise ProviderError("OpenAI rate or quota limit reached. Check API billing and retry later.") from None
        except APITimeoutError:
            raise ProviderError("The analysis request timed out. Try a shorter log or retry later.") from None
        except APIConnectionError:
            raise ProviderError("Could not connect to OpenAI. Check your internet connection.") from None
        except (ValidationError, ValueError):
            raise ProviderError("OpenAI returned an invalid structured analysis. No result was displayed.") from None
        except APIError:
            raise ProviderError("OpenAI could not complete the request. Check model access and service availability.") from None

        if response.status != "completed":
            raise ProviderError("OpenAI returned an incomplete analysis. Try a shorter log or a larger output limit.")
        for output in response.output:
            if output.type == "message" and any(part.type == "refusal" for part in output.content):
                raise ProviderError("OpenAI declined to analyze this input. No analysis was generated.")
        if response.output_parsed is None:
            raise ProviderError("OpenAI returned no structured analysis. No result was displayed.")
        return response.output_parsed
