"""Integration tests for EboFileServer against a mock aiohttp server.

These exercise the real HTTP client (headers, GET/POST, JSON parsing, ranged download) without a
robot — a small aiohttp app plays the robot's file server. The `session` fixture (conftest) is a
plain aiohttp client session; `robot` is the fake server.
"""

import pytest
from aiohttp import web

from enabot_local.fileserver import EboFileServer, EboFileServerError
from enabot_local.tunnel import ManualTunnel


@pytest.fixture
async def robot(aiohttp_server):
    """A fake robot file server; records the headers of the last request for assertions."""
    seen: dict = {"headers": {}}

    async def storage(request):
        seen["headers"] = dict(request.headers)
        return web.json_response(
            {"pic": 1, "video": 2, "task": 0, "used": 10, "total": 100, "status": 0}
        )

    async def days(request):
        assert request.query.get("tag") == "0"
        # firmware is sloppy with content-type: send JSON as text/plain
        return web.Response(
            text='{"dayNum":1,"list":["20260801"],"status":0}', content_type="text/plain"
        )

    async def files(request):
        body = await request.json()
        assert body["day"] == "20260801" and body["count"] == 200
        return web.json_response(
            {"list": [{"name": "EBO/Family/a.mp4", "start": 1000, "size": 5}], "status": 0}
        )

    async def index(request):
        return web.Response(text="Index of /\nRECORD/")

    async def download(request):
        data = b"0123456789"
        rng = request.headers.get("Range")
        if rng:
            start = int(rng.removeprefix("bytes=").split("-")[0])
            return web.Response(body=data[start:], status=206)
        return web.Response(body=data, status=200)

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/httpAction/getStorageDetails", storage)
    app.router.add_get("/httpAction/getRecordingDays", days)
    app.router.add_post("/httpAction/getRecordingAllFiles", files)
    app.router.add_get("/EBO/Family/a.mp4", download)
    server = await aiohttp_server(app)
    server.seen = seen
    return server


async def _fs(robot, session, **kw):
    base = await ManualTunnel(robot.host, robot.port).async_open()
    return EboFileServer(session, base, **kw)


async def test_probe(robot, session):
    fs = await _fs(robot, session)
    assert await fs.async_probe() is True


async def test_storage_details_sends_headers(robot, session):
    fs = await _fs(robot, session, sid="SID123", version="1")
    details = await fs.async_storage_details()
    assert (details.pic, details.total, details.status) == (1, 100, 0)
    assert robot.seen["headers"]["EBO-SID"] == "SID123"
    assert robot.seen["headers"]["VERSION"] == "1"


async def test_recording_days_tolerates_text_content_type(robot, session):
    fs = await _fs(robot, session)
    days = await fs.async_recording_days(tag=0)
    assert [d.day for d in days] == ["20260801"]


async def test_recording_files_post_body(robot, session):
    fs = await _fs(robot, session)
    files = await fs.async_recording_files("20260801")
    assert files[0].name == "EBO/Family/a.mp4"
    assert files[0].size == 5


async def test_download_full_and_ranged(robot, session):
    fs = await _fs(robot, session)
    files = await fs.async_recording_files("20260801")
    f = files[0]

    full = b"".join([chunk async for chunk in fs.async_stream(f, chunk=4)])
    assert full == b"0123456789"

    partial = b"".join([chunk async for chunk in fs.async_stream(f, start=3, chunk=4)])
    assert partial == b"3456789"


async def test_http_error_becomes_fileserver_error(robot, session):
    fs = EboFileServer(session, f"http://{robot.host}:{robot.port}")
    with pytest.raises(EboFileServerError):
        await fs._get_json("httpAction/doesNotExist")  # 404 -> error
