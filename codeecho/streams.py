"""
Keeps the exit status correct when the output streams cannot be written to.

:author: Ron Webb
:since: 2.0.0
"""

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress

import click
from logenrich import setup_logger

_logger = setup_logger("codeecho.streams")


def release_output() -> None:
    """Flush the output streams, discarding any that can no longer be written to.

    Without this, the interpreter's final flush of a closed pipe replaces the exit status with 120.
    A stream is ``None`` under ``pythonw.exe`` and some schedulers; there is nothing to release then.

    :since: 2.0.0
    """
    for name, stream in (("stdout", sys.stdout), ("stderr", sys.stderr)):
        if stream is None:
            continue
        try:
            stream.flush()
        except (OSError, ValueError) as exc:
            with suppress(OSError, ValueError):
                os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
            # Logged after redirecting, so that a broken stderr does not break the log call too.
            _logger.warning(
                "Discarding %s, which can no longer be written to: %s", name, exc
            )


@contextmanager
def _exit_2_on_failed_output() -> Iterator[None]:
    """Show Click errors here, and turn a failure to write any output into exit status 2.

    Click shows its errors outside its own broken-pipe handling, and answers a broken pipe with
    status 1, which means "findings".

    :since: 2.0.0
    """
    try:
        try:
            yield
        except click.ClickException as exc:
            exc.show()
            raise click.exceptions.Exit(2) from exc
    except OSError as exc:
        release_output()
        _logger.warning("codeecho failed while writing its output: %s", exc)
        raise click.exceptions.Exit(2) from exc


class PipeSafeCommand(click.Command):
    """A command whose exit status survives closed output pipes.

    Subclassing is Click's extension point: parsing, ``--help``, ``--version`` and usage errors
    all happen outside the command callback.

    :author: Ron Webb
    :since: 2.0.0
    """

    def make_context(self, *args, **kwargs) -> click.Context:
        """Parse the command line, which is where ``--help`` and ``--version`` are answered.

        :since: 2.0.0
        """
        with _exit_2_on_failed_output():
            return super().make_context(*args, **kwargs)

    def invoke(self, ctx: click.Context) -> object:
        """Run the command callback and show any usage error it raises.

        :since: 2.0.0
        """
        with _exit_2_on_failed_output():
            return super().invoke(ctx)
