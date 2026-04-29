"""Tests for autonovel-zh llm wrapper.

The wrapper bridges autonovel's call_writer/call_judge/call_review interface
to fiction-engine's ClaudeCLI subprocess wrapper. Drop-in replacement for
the upstream httpx-based call_writer functions.
"""
from unittest.mock import MagicMock, patch

import pytest

from llm import call_writer, call_judge, call_review, _get_cli


def test_call_writer_invokes_cli_with_prompt():
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "drafted prose"
        mock_get.return_value = cli

        result = call_writer("write a scene")

        assert result == "drafted prose"
        cli.call_raw.assert_called_once()
        kwargs = cli.call_raw.call_args.kwargs
        assert cli.call_raw.call_args.args[0] == "write a scene"
        assert kwargs.get("system") is None


def test_call_writer_passes_system_prompt():
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "ok"
        mock_get.return_value = cli

        call_writer("user msg", system="you are a novelist")

        kwargs = cli.call_raw.call_args.kwargs
        assert kwargs["system"] == "you are a novelist"


def test_call_writer_strips_thinking_blocks():
    """Claude CLI may emit <thinking>...</thinking> preamble; strip it."""
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = (
            "<thinking>let me plan</thinking>\n\nThe actual scene text."
        )
        mock_get.return_value = cli

        result = call_writer("write")

        assert "<thinking>" not in result
        assert result.strip() == "The actual scene text."


def test_call_writer_max_tokens_arg_accepted_but_ignored():
    """Upstream signatures pass max_tokens; CLI doesn't need it. Don't break callers."""
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "ok"
        mock_get.return_value = cli

        call_writer("write", max_tokens=16000)
        # Should not raise. max_tokens is silently ignored.


def test_call_writer_temperature_arg_accepted():
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "ok"
        mock_get.return_value = cli

        call_writer("write", temperature=0.8)


def test_call_judge_uses_same_cli_path():
    """call_judge is just an alias - same subprocess CLI underneath."""
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "verdict"
        mock_get.return_value = cli

        result = call_judge("evaluate this")

        assert result == "verdict"


def test_call_review_uses_same_cli_path():
    with patch("llm._get_cli") as mock_get:
        cli = MagicMock()
        cli.call_raw.return_value = "review"
        mock_get.return_value = cli

        result = call_review("review this")

        assert result == "review"


def test_get_cli_caches_instance():
    """_get_cli should return the same ClaudeCLI singleton."""
    import llm
    llm._cli_instance = None  # reset
    a = _get_cli()
    b = _get_cli()
    assert a is b
