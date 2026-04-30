"""LLM wrapper for autonovel-zh.

Bridges autonovel's `call_writer(prompt, max_tokens=N) -> str` interface
to fiction-engine's ClaudeCLI subprocess wrapper. Drop-in replacement for
the upstream httpx-based call_writer functions.

Usage:
    from llm import call_writer
    text = call_writer(prompt, system="...")  # max_tokens accepted but ignored
"""
from __future__ import annotations

import logging
import re
import sys
import time
from pathlib import Path

# Add fiction-engine to path so we can import its ClaudeCLI
_FE_ROOT = Path(__file__).resolve().parent.parent / "fiction-engine" / "src"
if str(_FE_ROOT) not in sys.path:
    sys.path.insert(0, str(_FE_ROOT))

from fiction_engine.claude_cli import ClaudeCLI  # noqa: E402
from fiction_engine.exceptions import CLIError, CLITimeoutError  # noqa: E402

logger = logging.getLogger("autonovel_zh.llm")

_cli_instance: ClaudeCLI | None = None

_THINKING_RE = re.compile(r"<thinking>.*?</thinking>\s*", re.DOTALL)

_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = (5, 20, 60)


def _get_cli() -> ClaudeCLI:
    """Lazy singleton — one CLI instance per process."""
    global _cli_instance
    if _cli_instance is None:
        _cli_instance = ClaudeCLI(timeout=7200)
    return _cli_instance


def _strip_preamble(text: str) -> str:
    """Strip <thinking> blocks the CLI may emit before the actual answer."""
    return _THINKING_RE.sub("", text).strip()


def _call_with_retry(prompt: str, system: str | None) -> str:
    """Invoke CLI with retry on transient CLIError (sandbox blips, version
    cache races, exit 71 from Meta CLI).

    Timeouts (CLITimeoutError) are NOT retried — by the time we hit 7200s,
    the model is genuinely stuck and another attempt will just waste 2 hours.
    """
    cli = _get_cli()
    last_exc: Exception | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            raw = cli.call_raw(prompt, system=system)
            return _strip_preamble(raw)
        except CLITimeoutError:
            raise
        except CLIError as exc:
            last_exc = exc
            if attempt == _MAX_ATTEMPTS:
                break
            wait = _BACKOFF_SECONDS[attempt - 1]
            logger.warning(
                "CLIError on attempt %d/%d (rc=%s); retrying in %ds: %s",
                attempt, _MAX_ATTEMPTS, exc.returncode, wait, str(exc)[:200],
            )
            print(
                f"  llm.py: CLIError attempt {attempt}/{_MAX_ATTEMPTS} "
                f"(rc={exc.returncode}); retry in {wait}s",
                file=sys.stderr,
            )
            time.sleep(wait)
    assert last_exc is not None
    raise last_exc


def call_writer(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> str:
    """Invoke the writer model via local Claude CLI.

    `max_tokens` and `temperature` are accepted for upstream signature
    compatibility but are not forwarded — the CLI manages these itself.
    """
    del max_tokens, temperature  # accepted, ignored
    return _call_with_retry(prompt, system=system)


def call_judge(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> str:
    """Same as call_writer — local CLI doesn't differentiate by role.

    Kept as a separate function so upstream call sites remain semantically
    clear (writer vs judge vs review).
    """
    del max_tokens, temperature
    return _call_with_retry(prompt, system=system)


def call_review(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> str:
    """Deep-review variant. Same backing CLI."""
    del max_tokens, temperature
    return _call_with_retry(prompt, system=system)
