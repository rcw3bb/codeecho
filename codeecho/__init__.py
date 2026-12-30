"""
codeecho - A developer tool that scans your codebase to detect and highlight ECHOES
of duplicated or near-duplicated code so you can refactor toward cleaner, more
maintainable designs.

:author: Ron Webb
:since: 1.0.0
"""

import sys

from env_dir_bootstrap import EnvDirBootstrap
from logenrich import setup_logger

__version__ = "2.0.0"

# This runs at import, before the CLI's own error handling exists. A broad handler is needed
# because logging.ini is user-editable and its values are evaluated.
try:
    _bootstrapper = EnvDirBootstrap(
        env_var="CODEECHO_CONFIG_DIR",
        resources=["logging.ini", ".ignore", "config.ini"],
        package="codeecho",
    )

    _bootstrapper.setup()

    CONF_DIR = str(_bootstrapper.get_dir())
    DEFAULT_IGNORE_PATH = _bootstrapper.resolve(".ignore")

    setup_logger("codeecho", conf_dir=CONF_DIR)
except Exception as exc:  # pylint: disable=broad-exception-caught
    sys.stderr.write(
        f"codeecho: cannot set up configuration or logging: {type(exc).__name__}: {exc}\n"
    )
    raise SystemExit(2) from exc
