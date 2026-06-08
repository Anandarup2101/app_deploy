"""
AWS Bedrock LLM provider for Healthcare Risk Intelligence Platform.

Supports hybrid authentication:
- Primary: boto3 with AWS SigV4 (when AWS_ACCESS_KEY_ID available)
- Fallback: Direct HTTP with bearer token (AWS_BEARER_TOKEN_BEDROCK)

Configuration via environment variables:
- AWS_REGION (default: us-east-1)
- BEDROCK_MODEL_ID (default: us.anthropic.claude-haiku-4-5-20251001-v1:0)
- AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY (for boto3)
- AWS_BEARER_TOKEN_BEDROCK (for bearer token auth)
"""
import asyncio
import json
import logging
import os
from dataclasses import dataclass

import boto3
import httpx

logger = logging.getLogger("llm")

# Bedrock token limits (with buffer)
MAX_TOKENS_BEDROCK = 200000
SAFE_TOKEN_LIMIT = 180000  # Leave 20k buffer
ESTIMATED_CHARS_PER_TOKEN = 4  # Rough estimate for token counting


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int


class BedrockProvider:
    name = "bedrock"

    def __init__(self) -> None:
        self.region = os.environ.get("AWS_REGION", "us-east-1")
        self.model = os.environ.get(
            "BEDROCK_MODEL_ID",
            "us.anthropic.claude-haiku-4-5-20251001-v1:0"
        )
        self.bearer = os.environ.get("AWS_BEARER_TOKEN_BEDROCK", "").strip()
        self.endpoint = f"https://bedrock-runtime.{self.region}.amazonaws.com"

        self.client = None
        self.use_bearer = False
        self.use_boto3 = False

        # Try bearer token first (recommended for simple setup)
        if self.bearer and self.bearer.startswith("bedrock-api-key-"):
            self.use_bearer = True
            logger.info("Bedrock: Using bearer token authentication")
        else:
            logger.debug("Bedrock: Bearer token not configured, trying boto3 credentials")

            # Fallback to boto3 with AWS credentials
            try:
                creds = boto3.Session().get_credentials()
                if creds:
                    self.client = boto3.client("bedrock-runtime", region_name=self.region)
                    self.use_boto3 = True
                    logger.info(
                        "Bedrock: Using boto3 + AWS SigV4 authentication (region=%s)",
                        self.region,
                    )
                else:
                    logger.warning("Bedrock: No AWS credentials found")
            except Exception as e:
                logger.debug("Bedrock: boto3 initialization issue: %s", str(e)[:100])

        if not self.configured():
            logger.warning(
                "Bedrock: No valid authentication method found. "
                "Set AWS_BEARER_TOKEN_BEDROCK or AWS credentials in environment."
            )

    def configured(self) -> bool:
        return self.use_boto3 or self.use_bearer

    def _validate_payload_size(self, payload: dict) -> dict:
        """
        Validate and truncate payload if it exceeds token limits.
        Estimates tokens based on character count and truncates messages if needed.
        """
        # Estimate total tokens
        json_str = json.dumps(payload)
        estimated_tokens = len(json_str) // ESTIMATED_CHARS_PER_TOKEN
        
        if estimated_tokens > SAFE_TOKEN_LIMIT:
            logger.warning(
                f"⚠️  Payload size warning: ~{estimated_tokens:,} tokens (limit: {SAFE_TOKEN_LIMIT:,})"
            )
            
            # Truncate messages if they're the culprit
            if "messages" in payload and isinstance(payload["messages"], list):
                messages = payload["messages"]
                
                # Keep system prompt but truncate user message content
                if len(messages) > 0:
                    for msg in messages:
                        if msg.get("role") == "user" and "content" in msg:
                            content = msg["content"]
                            if isinstance(content, str) and len(content) > 50000:
                                # Truncate to 50k chars (~12.5k tokens)
                                msg["content"] = content[:50000] + "\n[TRUNCATED...]"
                                logger.warning("⚠️  Truncated user message to prevent token limit")
                                break
        
        return payload

    async def chat(
        self,
        messages: list[dict],
        system: str = "",
        max_tokens: int = 800,
    ) -> str:
        if not self.configured():
            raise RuntimeError(
                "Bedrock not configured. Set AWS credentials or AWS_BEARER_TOKEN_BEDROCK env var."
            )

        payload = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            payload["system"] = system

        if self.use_boto3:
            return await self._chat_boto3(payload)
        else:
            return await self._chat_bearer(payload)

    async def _chat_boto3(self, payload: dict) -> str:
        """Call Bedrock using boto3 with AWS SigV4."""
        try:
            # 🔥 Validate payload size before sending
            payload = self._validate_payload_size(payload)
            
            logger.debug("Bedrock: invoke_model with boto3, model=%s", self.model)
            response = self.client.invoke_model(
                modelId=self.model,
                contentType="application/json",
                body=json.dumps(payload),
            )

            response_body = json.loads(response.get("body").read())
            logger.debug("Bedrock: Response keys: %s", list(response_body.keys()))

            parts = response_body.get("content", [])
            text = "".join(
                p.get("text", "") for p in parts if p.get("type") == "text"
            )

            if not text:
                logger.warning("Bedrock: Empty response content")
            else:
                logger.debug("Bedrock: Got %d chars", len(text))

            return text.strip()
        except Exception as e:
            logger.error("Bedrock: boto3 invoke_model failed: %s", str(e)[:300])
            raise RuntimeError(f"Bedrock boto3 error: {str(e)[:100]}")

    async def _chat_bearer(self, payload: dict) -> str:
        """Call Bedrock using bearer token via httpx."""
        try:
            # 🔥 Validate payload size before sending
            payload = self._validate_payload_size(payload)
            
            url = f"{self.endpoint}/model/{self.model}/invoke"
            headers = {
                "Authorization": f"Bearer {self.bearer}",
                "Content-Type": "application/json",
            }

            logger.debug("Bedrock: invoke via bearer token, model=%s", self.model)
            async with httpx.AsyncClient(timeout=30.0) as cli:
                r = await cli.post(
                    url, headers=headers, content=json.dumps(payload)
                )
                r.raise_for_status()
                data = r.json()

            logger.debug("Bedrock: Bearer response keys: %s", list(data.keys()))

            parts = data.get("content", [])
            text = "".join(
                p.get("text", "") for p in parts if p.get("type") == "text"
            )

            if not text:
                logger.warning("Bedrock: Empty response content")
            else:
                logger.debug("Bedrock: Got %d chars", len(text))

            return text.strip()
        except httpx.HTTPStatusError as e:
            logger.error(
                "Bedrock: Bearer token HTTP error %d: %s",
                e.response.status_code,
                e.response.text[:500],
            )
            raise RuntimeError(
                f"Bedrock API error {e.response.status_code}: {e.response.text[:200]}"
            )
        except Exception as e:
            logger.error("Bedrock: Bearer token request failed: %s", str(e)[:300])
            raise RuntimeError(f"Bedrock bearer error: {str(e)[:100]}")

    async def stream(
        self,
        messages: list[dict],
        system: str = "",
        max_tokens: int = 800,
    ):
        """Native Bedrock streaming. Supports both boto3 and bearer token auth."""
        if not self.configured():
            raise RuntimeError("Bedrock not configured")

        payload = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            payload["system"] = system

        if self.use_boto3:
            async for delta in self._stream_boto3(payload):
                yield delta
        else:
            async for delta in self._stream_bearer(payload):
                yield delta

    async def _stream_boto3(self, payload: dict):
        """Stream using boto3's invoke_model_with_response_stream."""
        try:
            logger.debug("Bedrock: Starting boto3 streaming, model=%s", self.model)

            response = self.client.invoke_model_with_response_stream(
                modelId=self.model,
                contentType="application/json",
                body=json.dumps(payload),
            )

            for event in response.get("body").iter_events():
                try:
                    chunk = event.get("ContentBlockDelta")
                    if chunk:
                        delta = chunk.get("delta", {})
                        if delta.get("type") == "text_delta":
                            text = delta.get("text", "")
                            if text:
                                logger.debug(
                                    "Bedrock: boto3 stream delta: %d chars",
                                    len(text),
                                )
                                yield text
                except Exception as e:
                    logger.warning(
                        "Bedrock: Error processing boto3 event: %s", str(e)[:100]
                    )
                    continue
        except Exception as e:
            logger.error("Bedrock: boto3 streaming failed: %s", str(e)[:300])
            raise RuntimeError(f"Bedrock boto3 streaming error: {str(e)[:100]}")

    async def _stream_bearer(self, payload: dict):
        """Stream using bearer token via httpx.

        Note: Bedrock's event-stream format is complex binary protocol.
        For bearer token auth, we use the non-streaming endpoint and emit word chunks.
        """
        try:
            logger.debug(
                "Bedrock: Bearer streaming - using non-streaming endpoint with word chunking"
            )

            # Use regular invoke endpoint (not invoke-with-response-stream)
            url = f"{self.endpoint}/model/{self.model}/invoke"
            headers = {
                "Authorization": f"Bearer {self.bearer}",
                "Content-Type": "application/json",
            }

            # Get full response first
            async with httpx.AsyncClient(timeout=60.0) as cli:
                r = await cli.post(url, headers=headers, content=json.dumps(payload))
                r.raise_for_status()
                data = r.json()

            logger.debug("Bedrock: Bearer response keys: %s", list(data.keys()))

            # Extract text from response
            parts = data.get("content", [])
            full_text = "".join(
                p.get("text", "") for p in parts if p.get("type") == "text"
            )

            if not full_text:
                logger.warning("Bedrock: Empty response content")
                return

            logger.debug("Bedrock: Got %d chars, emitting word-by-word", len(full_text))

            # Emit word-by-word for streaming UX
            words = full_text.split(" ")
            for word in words:
                yield word + " "

        except httpx.HTTPStatusError as e:
            logger.error(
                "Bedrock: Bearer token HTTP error %d: %s",
                e.response.status_code,
                e.response.text[:500],
            )
            raise RuntimeError(f"Bedrock API error {e.response.status_code}")
        except Exception as e:
            logger.error("Bedrock: Bearer token streaming failed: %s", str(e)[:300])
            raise RuntimeError(f"Bedrock bearer streaming error: {str(e)[:100]}")


class LLMService:
    """Main LLM service using Bedrock provider."""

    def __init__(self) -> None:
        self.bedrock = BedrockProvider()
        if not self.bedrock.configured():
            logger.error(
                "Bedrock not configured. Set AWS_BEARER_TOKEN_BEDROCK env var."
            )

    async def chat(
        self,
        messages: list[dict],
        system: str = "",
        max_tokens: int = 800,
    ) -> LLMResponse:
        """Call Bedrock chat API."""
        if not self.bedrock.configured():
            raise RuntimeError(
                "Bedrock not configured. Set AWS_BEARER_TOKEN_BEDROCK env var."
            )
        import time

        t0 = time.time()
        try:
            logger.info("Calling Bedrock chat API")
            text = await self.bedrock.chat(
                messages, system=system, max_tokens=max_tokens
            )
            latency_ms = int((time.time() - t0) * 1000)
            logger.info("Bedrock chat success (%dms)", latency_ms)
            return LLMResponse(
                text=text,
                provider="bedrock",
                model=self.bedrock.model,
                latency_ms=latency_ms,
            )
        except Exception as e:
            logger.error("Bedrock chat failed: %s", str(e)[:200])
            raise

    async def stream(
        self,
        messages: list[dict],
        system: str = "",
        max_tokens: int = 800,
    ):
        """Stream Bedrock chat API responses."""
        if not self.bedrock.configured():
            raise RuntimeError(
                "Bedrock not configured. Set AWS_BEARER_TOKEN_BEDROCK env var."
            )
        try:
            logger.info("Starting Bedrock chat stream")
            async for delta in self.bedrock.stream(
                messages, system=system, max_tokens=max_tokens
            ):
                yield {
                    "type": "delta",
                    "text": delta,
                    "provider": "bedrock",
                }
        except Exception as e:
            logger.error("Bedrock streaming failed: %s", str(e)[:200])
            yield {
                "type": "error",
                "text": f"Streaming failed: {str(e)[:100]}",
            }


# Lazy initialization - only create when needed
_llm_service = None


def get_llm_service() -> LLMService:
    """Get or create the LLM service singleton."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


# For backward compatibility with direct import
class _LazyLLMService:
    """Lazy proxy for LLMService - delays initialization until first use."""
    
    def __getattr__(self, name):
        service = get_llm_service()
        return getattr(service, name)


llm_service = _LazyLLMService()
