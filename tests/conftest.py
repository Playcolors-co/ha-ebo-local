"""Pytest config for the EBO Local unit tests.

The integration's ``custom_components/enabot_local/__init__.py`` imports Home Assistant, which isn't
(and needn't be) installed to test the transport-independent core. So we expose the package's pure
modules under a synthetic top-level package ``enabot_local`` whose ``__init__`` is never executed —
tests import ``enabot_local.models`` / ``enabot_local.fileserver`` / ``enabot_local.tunnel`` directly, and
relative imports inside them still resolve via the package ``__path__``.
"""

import os
import sys
import types

import aiohttp
import pytest

_PKG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "custom_components",
    "enabot_local",
)

if "enabot_local" not in sys.modules:
    _pkg = types.ModuleType("enabot_local")
    _pkg.__path__ = [_PKG_DIR]  # make it a package without running the real __init__.py
    sys.modules["enabot_local"] = _pkg

# aiohttp's pytest plugin runs `async def test_*` natively (its "pyloop" loop) — no asyncio marker.
pytest_plugins = ["aiohttp.pytest_plugin"]


@pytest.fixture
async def session():
    """A plain aiohttp client session for talking to the mock robot server."""
    async with aiohttp.ClientSession() as s:
        yield s
