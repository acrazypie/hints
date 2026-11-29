"""Optional local extensions.

Any folder in the project root that contains a `hints_plugin.py` is loaded when hints starts.
A plugin can provide:
  register_cli(subparsers) -> {command_name: function(args, cfg)}
  tui_panes(cfg)           -> [TabPane, ...] added to the terminal app
A plugin that fails to load is skipped with a warning; hints keeps working without it.
"""

from __future__ import annotations

import importlib
import logging
from pathlib import Path
from collections.abc import Iterator

PROJECT = Path(__file__).resolve().parent.parent
log = logging.getLogger("hints.plugins")


def _modules() -> Iterator:
    for path in sorted(PROJECT.glob("*/hints_plugin.py")):
        name = path.parent.name
        try:
            yield importlib.import_module(f"{name}.hints_plugin")
        except Exception as exc:  # a broken plugin must not break hints
            log.warning("plugin %s not loaded: %s", name, exc)


def register_cli(subparsers) -> dict:
    commands: dict = {}
    for module in _modules():
        if hasattr(module, "register_cli"):
            commands.update(module.register_cli(subparsers))
    return commands


def tui_panes(cfg) -> list:
    panes: list = []
    for module in _modules():
        if hasattr(module, "tui_panes"):
            panes.extend(module.tui_panes(cfg))
    return panes
