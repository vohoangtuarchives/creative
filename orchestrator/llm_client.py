"""
Multi-LLM Client with priority, retry, and automatic failover.
Supports: OpenAI Chat Completions, OpenAI Responses API
"""
import json
import os
import re
import time
import random
import requests
from datetime import datetime, timedelta
from typing import Optional, List, Dict

from utils import AllProvidersFailed

# Token cost tracker
try:
    from autonomous.token_tracker import TokenTracker
    _tracker_available = True
except ImportError:
    TokenTracker = None
    _tracker_available = False

# Circuit breaker for API resilience
try:
    from autonomous.circuit_breaker import CircuitBreakerRegistry, CircuitBreakerOpen
except ImportError:
    CircuitBreakerRegistry = None
    CircuitBreakerOpen = Exception


class ProviderConfig:
    def __init__(
        self,
        name: str,
        provider_type: str,  # "chat" | "responses" | "cloudflare"
        api_key: str = "",
        base_url: str = "",
        model: str = "",
        timeout: int = 120,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        enabled: bool = True,
    ):
        self.name = name
        self.provider_type = provider_type
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.enabled = enabled

        # Build endpoint
        if provider_type == "responses":
            self.endpoint = self.base_url
        else:
            self.endpoint = f"{self.base_url}/chat/completions"


class MultiLLMClient:
    """Client with automatic failover across multiple providers.
    
    Features:
    - Sticky provider: keep using same provider while it succeeds
    - Cooldown on error: wait 30min before retrying a failed provider
    - Delay on success: sleep 2s after each successful call to avoid rate limit
    - Token limit: configurable max_tokens per request
    """

    def __init__(self, providers: Optional[List[ProviderConfig]] = None):
        self.providers: List[ProviderConfig] = providers or self._load_from_env()
        self.health_status: Dict[str, dict] = {}
        self.current_provider_idx = 0
        self._sticky_provider: Optional[str] = None
        self._cooldown_until: Dict[str, float] = {}
        self._init_health()
        self._tracker = TokenTracker() if _tracker_available else None

    def _init_health(self):
        for p in self.providers:
            self.health_status[p.name] = {
                "healthy": True,
                "last_failure": None,
                "consecutive_failures": 0,
                "total_failures": 0,
                "total_successes": 0,
            }

    @staticmethod
    def _load_from_env() -> List[ProviderConfig]:
        """Load provider chain from environment variables."""
        providers = []

        # Primary provider
        primary_type = os.getenv("LLM_PRIMARY_TYPE", "responses")
        if os.getenv("LLM_PRIMARY_BASE_URL"):
            providers.append(
                ProviderConfig(
                    name="primary",
                    provider_type=primary_type,
                    api_key=os.getenv("LLM_PRIMARY_API_KEY", ""),
                    base_url=os.getenv("LLM_PRIMARY_BASE_URL", ""),
                    model=os.getenv("LLM_PRIMARY_MODEL", "gpt-4o-mini"),
                    max_retries=int(os.getenv("LLM_PRIMARY_RETRIES", "3")),
                )
            )

        # MiniMax (M2.7 reasoning model, 4500 req/5hrs, 50 images/day, 100 songs/day)
        if os.getenv("LLM_MINIMAX_API_KEY"):
            providers.append(
                ProviderConfig(
                    name="minimax",
                    provider_type="chat",
                    api_key=os.getenv("LLM_MINIMAX_API_KEY"),
                    base_url="https://api.minimax.io/v1",
                    model=os.getenv("LLM_MINIMAX_MODEL", "MiniMax-M2.7"),
                    max_retries=2,
                    timeout=int(os.getenv("LLM_MINIMAX_TIMEOUT", "120")),
                )
            )

        # DeepSeek (fast, cheap, high-quality reasoning)
        # Model: deepseek-v4-pro until 2026-05-30, then deepseek-v4-flash
        _today = datetime.now().date()
        _deepseek_model = "deepseek-v4-pro" if _today <= datetime(2026, 5, 30).date() else "deepseek-v4-flash"
        if os.getenv("LLM_DEEPSEEK_API_KEY"):
            providers.append(
                ProviderConfig(
                    name="deepseek",
                    provider_type="chat",
                    api_key=os.getenv("LLM_DEEPSEEK_API_KEY"),
                    base_url=os.getenv("LLM_DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
                    model=os.getenv("LLM_DEEPSEEK_MODEL", _deepseek_model),
                    max_retries=2,
                    timeout=int(os.getenv("LLM_DEEPSEEK_TIMEOUT", "60")),
                )
            )

        # Secondary provider (same API, different model)
        secondary_type = os.getenv("LLM_SECONDARY_TYPE", "responses")
        if os.getenv("LLM_SECONDARY_BASE_URL"):
            providers.append(
                ProviderConfig(
                    name="secondary",
                    provider_type=secondary_type,
                    api_key=os.getenv("LLM_SECONDARY_API_KEY", ""),
                    base_url=os.getenv("LLM_SECONDARY_BASE_URL", ""),
                    model=os.getenv("LLM_SECONDARY_MODEL", "gpt-4o"),
                    max_retries=int(os.getenv("LLM_SECONDARY_RETRIES", "2")),
                )
            )

        # Fallback provider
        fallback_type = os.getenv("LLM_FALLBACK_TYPE", "chat")
        if os.getenv("LLM_FALLBACK_BASE_URL"):
            providers.append(
                ProviderConfig(
                    name="fallback",
                    provider_type=fallback_type,
                    api_key=os.getenv("LLM_FALLBACK_API_KEY", ""),
                    base_url=os.getenv("LLM_FALLBACK_BASE_URL", ""),
                    model=os.getenv("LLM_FALLBACK_MODEL", "kimi-for-coding"),
                    max_retries=int(os.getenv("LLM_FALLBACK_RETRIES", "2")),
                )
            )

        # Cloudflare AI (free tier — low priority)
        if os.getenv("LLM_CF_ENABLED", "false").lower() == "true" and os.getenv("LLM_CF_API_KEY"):
            providers.append(
                ProviderConfig(
                    name="cloudflare",
                    provider_type="cloudflare",
                    api_key=os.getenv("LLM_CF_API_KEY", ""),
                    base_url=os.getenv("LLM_CF_BASE_URL", ""),
                    model=os.getenv("LLM_CF_MODEL", "@cf/meta/llama-3-8b-instruct"),
                    max_retries=2,
                    timeout=int(os.getenv("LLM_CF_TIMEOUT", "30")),
                )
            )

        if not providers:
            # Legacy single-provider config
            provider = os.getenv("LLM_PROVIDER", "chat").lower()
            base_url = os.getenv("LLM_BASE_URL", "")
            api_key = os.getenv("LLM_API_KEY", "")
            model = os.getenv("LLM_MODEL", "kimi-for-coding")

            if base_url.endswith("/responses"):
                ptype = "responses"
            else:
                ptype = "chat"

            providers.append(
                ProviderConfig(
                    name="default",
                    provider_type=ptype,
                    api_key=api_key,
                    base_url=base_url,
                    model=model,
                )
            )

        return providers

    def _get_circuit_breaker(self, provider_name: str):
        """Get or create circuit breaker for a provider."""
        if CircuitBreakerRegistry is None:
            return None
        return CircuitBreakerRegistry.get(
            provider_name,
            failure_threshold=3,
            recovery_timeout=60.0,
            half_open_max_calls=1,
            success_threshold=2,
        )

    def generate_with_provider(
        self,
        provider_name: str,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Generate text using a specific provider by name.
        
        Use this for role-specific tasks:
        - "minimax" → World memory, long context
        - "primary" → GPT-5.5 → Planning, architecture, editing
        - "deepseek" → Logic, consistency, reasoning
        - "fallback" → Kimi → Emotional writing, dialogue
        """
        provider = next((p for p in self.providers if p.name == provider_name), None)
        if not provider:
            # Fallback to standard generate if provider not found
            return self.generate(prompt, system, temperature, max_tokens)
        
        for attempt in range(1, provider.max_retries + 1):
            try:
                result = self._call_provider(
                    provider, prompt, system, temperature, max_tokens
                )
                health = self.health_status[provider.name]
                health["healthy"] = True
                health["total_successes"] += 1
                time.sleep(2)
                return result
            except Exception as e:
                if attempt < provider.max_retries:
                    delay = provider.retry_delay * (2 ** (attempt - 1))
                    delay += random.uniform(0, 1)
                    time.sleep(delay)
                else:
                    health = self.health_status[provider.name]
                    health["healthy"] = False
                    health["last_failure"] = datetime.now()
                    health["total_failures"] += 1
                    # Fallback to standard generate with failover chain
                    print(f"[{provider_name}] Failed, falling back to failover chain")
                    return self.generate(prompt, system, temperature, max_tokens)
        return ""

    def generate_fast(self, prompt: str, system: str = "", temperature: float = 0.3) -> str:
        """
        Generate text using cloud API for non-creative tasks.
        Use for: health checks, monitoring, feedback loop, data extraction.
        """
        return self.generate(prompt, system, temperature, max_tokens=500, use_sticky=False)

    def _is_in_cooldown(self, provider_name: str) -> bool:
        """Check if provider is in 30-minute cooldown after error."""
        until = self._cooldown_until.get(provider_name, 0)
        return time.time() < until

    def generate(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        use_sticky: bool = True,
    ) -> str:
        """Generate text with sticky provider, cooldown, delay, and failover.
        
        Args:
            prompt: The user prompt
            system: System instructions
            temperature: Sampling temperature
            max_tokens: Max tokens for this request (default 1000 for primary)
            use_sticky: If True, keep using the same provider while it succeeds
        """
        errors = []

        # Sticky behavior: try to reuse last successful provider first
        provider_order = list(enumerate(self.providers))
        if use_sticky and self._sticky_provider:
            sticky_idx = next(
                (i for i, p in enumerate(self.providers) if p.name == self._sticky_provider),
                None,
            )
            if sticky_idx is not None and not self._is_in_cooldown(self._sticky_provider):
                # Move sticky provider to front
                provider_order = [(sticky_idx, self.providers[sticky_idx])] + [
                    (i, p) for i, p in enumerate(self.providers) if i != sticky_idx
                ]

        for idx, provider in provider_order:
            if not provider.enabled:
                continue

            # Skip if in 30min cooldown
            if self._is_in_cooldown(provider.name):
                errors.append(f"{provider.name}: COOLDOWN (30min after error)")
                continue

            # Circuit breaker check
            cb = self._get_circuit_breaker(provider.name)
            if cb and not cb.can_execute():
                errors.append(f"{provider.name}: CIRCUIT OPEN (retry after {cb.recovery_timeout:.0f}s)")
                continue

            health = self.health_status[provider.name]

            for attempt in range(1, provider.max_retries + 1):
                try:
                    # Use caller-specified max_tokens (novel pipeline passes 1000)
                    effective_max = max_tokens

                    result = self._call_provider(
                        provider, prompt, system, temperature, effective_max
                    )

                    # Mark as healthy
                    health["healthy"] = True
                    health["consecutive_failures"] = 0
                    health["total_successes"] += 1
                    self.current_provider_idx = idx

                    # Sticky: remember this provider
                    if use_sticky:
                        self._sticky_provider = provider.name

                    # Record circuit breaker success
                    if cb:
                        cb.record_success()

                    if idx > 0 and not (use_sticky and self._sticky_provider == provider.name):
                        print(f"[FAILOVER] Using backup provider: {provider.name}")

                    # Record token usage
                    if self._tracker:
                        try:
                            self._tracker.record(
                                provider=provider.name,
                                prompt=prompt,
                                response=result,
                                model=provider.model,
                                status="success",
                            )
                        except Exception:
                            pass

                    # Record API usage in Agent CMS
                    try:
                        from agent_cms.shared_memory import SharedMemory
                        mem = SharedMemory()
                        estimated_tokens = int(len(prompt) * 1.5 + len(result) * 1.5)
                        mem.record_api_call(provider.name, tokens_used=estimated_tokens)
                    except Exception:
                        pass

                    # Delay 2s after success to avoid rate limit
                    time.sleep(2)

                    return result

                except Exception as e:
                    error_msg = str(e)
                    errors.append(f"{provider.name} (attempt {attempt}): {error_msg}")

                    # Record failed call
                    if self._tracker:
                        try:
                            self._tracker.record(
                                provider=provider.name,
                                prompt=prompt,
                                response="",
                                model=provider.model,
                                status="error",
                            )
                        except Exception:
                            pass

                    # Record circuit breaker failure
                    if cb:
                        cb.record_failure()

                    # Exponential backoff with jitter
                    if attempt < provider.max_retries:
                        delay = provider.retry_delay * (2 ** (attempt - 1))
                        delay += random.uniform(0, 1)
                        time.sleep(delay)

            # All retries exhausted for this provider
            health["healthy"] = False
            health["last_failure"] = datetime.now()
            health["consecutive_failures"] += 1
            health["total_failures"] += 1

            # Activate 30-minute cooldown
            self._cooldown_until[provider.name] = time.time() + 1800
            if use_sticky and self._sticky_provider == provider.name:
                self._sticky_provider = None

        # All providers failed
        error_summary = "\n".join(errors)
        raise AllProvidersFailed(error_summary)

    def _call_provider(
        self,
        provider: ProviderConfig,
        prompt: str,
        system: str,
        temperature: float,
        max_tokens: Optional[int] = None,
    ) -> str:
        if provider.provider_type == "responses":
            return self._call_responses(provider, prompt, system, temperature, max_tokens)
        elif provider.provider_type == "cloudflare":
            return self._call_cloudflare(provider, prompt, system, temperature, max_tokens)
        else:
            return self._call_chat(provider, prompt, system, temperature, max_tokens)

    def _call_chat(self, provider, prompt, system, temperature, max_tokens=None):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": provider.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens if max_tokens else 4000,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {provider.api_key}",
        }
        # Kimi Code needs claude-code User-Agent
        if "kimi.com" in provider.base_url:
            headers["User-Agent"] = "claude-code/0.1"

        resp = requests.post(
            provider.endpoint, json=payload, headers=headers, timeout=provider.timeout
        )
        resp.raise_for_status()
        data = resp.json()
        msg = data["choices"][0]["message"]
        content = msg.get("content", "")
        reasoning = msg.get("reasoning_content", "")
        if not content.strip() and reasoning.strip():
            content = reasoning.strip()
        # Strip <think> tags (MiniMax reasoning)
        content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
        return content

    def _call_responses(self, provider, prompt, system, temperature, max_tokens=None):
        instructions = system if system else "Bạn là một trợ lý AI hữu ích."
        payload = {
            "model": provider.model,
            "instructions": instructions,
            "input": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {provider.api_key}",
        }
        resp = requests.post(
            provider.endpoint, json=payload, headers=headers, timeout=provider.timeout
        )
        resp.raise_for_status()
        data = resp.json()
        for item in data.get("output", []):
            if item.get("type") == "message" and item.get("role") == "assistant":
                for content_item in item.get("content", []):
                    if content_item.get("type") == "output_text":
                        return content_item.get("text", "")
        return ""

    def _call_cloudflare(self, provider, prompt, system, temperature, max_tokens=None):
        """Call Cloudflare Workers AI API."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {"messages": messages}
        if max_tokens:
            payload["max_tokens"] = max_tokens

        endpoint = f"{provider.base_url}/{provider.model}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {provider.api_key}",
        }
        resp = requests.post(endpoint, json=payload, headers=headers, timeout=provider.timeout)
        resp.raise_for_status()
        data = resp.json()

        if not data.get("success"):
            errors = data.get("errors", [])
            raise Exception(f"Cloudflare AI error: {errors}")

        result = data.get("result", {})
        # Cloudflare returns response directly or in messages format
        if "response" in result:
            return result["response"]

        # Try standard message format
        for msg in result.get("messages", []):
            if msg.get("role") == "assistant":
                return msg.get("content", "")

        return ""

    def health_report(self) -> dict:
        """Return health status of all providers."""
        return {
            name: {
                "healthy": info["healthy"],
                "consecutive_failures": info["consecutive_failures"],
                "total_failures": info["total_failures"],
                "total_successes": info["total_successes"],
            }
            for name, info in self.health_status.items()
        }


class LLMWrapper:
    """Wraps MultiLLMClient to force a specific provider.
    
    Usage:
        minimax_llm = LLMWrapper(client, "minimax")
        result = minimax_llm.generate("prompt...")
    """
    def __init__(self, client: MultiLLMClient, provider_name: str):
        self.client = client
        self.provider = provider_name

    def generate(self, prompt: str, system: str = "", temperature: float = 0.7, max_tokens: Optional[int] = None) -> str:
        return self.client.generate_with_provider(
            self.provider, prompt, system, temperature, max_tokens
        )


if __name__ == "__main__":
    client = MultiLLMClient()
    print("Providers:", [p.name for p in client.providers])
    print("Health:", client.health_report())
