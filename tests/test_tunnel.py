"""Tests for the tunnel transport abstraction."""

import os
import stat

import pytest

from enabot_local.tunnel import ManualTunnel, NativeKalayTunnel


async def test_manual_tunnel_returns_base_url():
    assert await ManualTunnel("127.0.0.1", 9920).async_open() == "http://127.0.0.1:9920"


async def test_manual_tunnel_close_is_noop():
    t = ManualTunnel("h", 1)
    assert await t.async_close() is None


async def test_native_tunnel_starts_helper_and_reads_ready(tmp_path):
    helper = tmp_path / "helper"
    helper.write_text(
        "#!/bin/sh\n"
        "test \"$EBO_UID\" = UID123 || exit 10\n"
        "test \"$EBO_REMOTE_PORT\" = 9036 || exit 11\n"
        "echo READY http://127.0.0.1:$EBO_LOCAL_PORT\n"
        "sleep 30\n"
    )
    helper.chmod(helper.stat().st_mode | stat.S_IXUSR)

    tunnel = NativeKalayTunnel(
        helper=os.fspath(helper),
        uid="UID123",
        license_key="LICENSE",
        identity="IDENTITY",
        token="TOKEN",
        local_port=9920,
        startup_timeout=2,
    )
    try:
        assert await tunnel.async_open() == "http://127.0.0.1:9920"
    finally:
        await tunnel.async_close()


async def test_native_tunnel_rejects_unexpected_helper_output(tmp_path):
    helper = tmp_path / "helper"
    helper.write_text("#!/bin/sh\necho NOPE\n")
    helper.chmod(helper.stat().st_mode | stat.S_IXUSR)

    tunnel = NativeKalayTunnel(
        helper=os.fspath(helper),
        uid="UID123",
        license_key="LICENSE",
        identity="IDENTITY",
        token="TOKEN",
        local_port=9920,
        startup_timeout=2,
    )
    with pytest.raises(RuntimeError):
        await tunnel.async_open()
