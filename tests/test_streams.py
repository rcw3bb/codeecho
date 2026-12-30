"""
Tests for codeecho.streams.

:author: Ron Webb
:since: 2.0.0
"""

import sys
from types import SimpleNamespace

from codeecho.streams import release_output


def test_release_output_logs_a_stream_it_has_to_discard(monkeypatch, caplog):
    def broken_flush():
        raise OSError("pipe closed")

    def no_descriptor():
        raise OSError("no descriptor")

    monkeypatch.setattr(
        sys, "stdout", SimpleNamespace(flush=broken_flush, fileno=no_descriptor)
    )
    release_output()
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert any("stdout" in message and "pipe closed" in message for message in warnings)
