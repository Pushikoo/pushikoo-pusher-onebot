import asyncio
import json
from contextlib import asynccontextmanager
from unittest.mock import Mock, patch

import httpx
import pytest
from jsonschema import Draft202012Validator
from pushikoo_sdk import Message
from pushikoo_sdk.testing import plugin_client

from pushikoo_pusher_onebot import OneBot


@pytest.fixture
async def test_client():
    async with plugin_client(OneBot()) as test:
        yield test


@pytest.fixture
def context():
    return {
        "instance_id": "AmiyaToLangwo",
        "timezone": "Asia/Shanghai",
        "config": {"bots": {"amiya": {"url": "http://onebot.test:3000/api/"}}},
        "instance_config": {
            "bot": "amiya",
            "contact": {"id": "123456", "private": False},
        },
    }


@pytest.fixture
def bot(test_client):
    # Only replace the outgoing OneBot transport, not the SDK host or plugin.
    handler = Mock(
        return_value=httpx.Response(200, json={"status": "ok", "retcode": 0})
    )
    client = httpx.AsyncClient

    def mock_client(*, proxy, **kwargs):
        handler.proxy = proxy
        return client(transport=httpx.MockTransport(handler), **kwargs)

    with patch("pushikoo_pusher_onebot.api.httpx.AsyncClient", mock_client):
        yield handler


async def push(test, context, body="**hello**"):
    message = Message(
        source_id="one",
        ts="2026-12-21T12:34:00Z",
        title="*Title*",
        author={"name": "Amiya"},
        urls=["https://example.org/post"],
        body=body,
    )
    return await test.call("/pusher/push", message=message, context=context)


def add_image(test, context, public_url=None):
    key = test.host.add_file(b"image", "image/png")
    context.setdefault("files", {})[key] = test.host.info(key) | {
        "width": 1,
        "height": 2,
        "public_url": public_url,
    }
    return key, f"![pic](pushikoo://files/{key})"


def payload(bot):
    bot.assert_called_once()
    return json.loads(bot.call_args.args[0].content)


async def test_manifest_and_legacy_schema(test_client, context):
    manifest = (await test_client.client.get("/manifest")).json()
    assert manifest["name"] == "pushikoo-pusher-onebot" and manifest["role"] == "pusher"
    schema = manifest["config_schema"]
    token = schema["$defs"]["Bot"]["properties"]["token"]
    assert token["writeOnly"] and "default" not in token
    config = Draft202012Validator(schema)
    instance = Draft202012Validator(manifest["instance_config_schema"])
    bots = context["config"]["bots"]
    bots["other"] = dict(bots["amiya"], token=None, request_timeout_seconds=42)
    bots["amiya"]["token"] = "mock"
    config.validate(context["config"])
    for method in ("file", "url", "base64"):
        instance.validate(
            context["instance_config"]
            | {"image_send_method": method, "max_image_count": 15}
        )
    assert not config.is_valid({"bots": {"bot0": {}}})
    bots["other"]["request_timeout_seconds"] = 0
    assert not config.is_valid(context["config"])


async def test_template_group_auth_proxy_timeout(test_client, context, bot):
    context["config"]["bots"]["amiya"].update(token="mock", request_timeout_seconds=17)
    context["proxy"] = {"http": "http://proxy.test:8080", "https": "http://other.test"}
    response = await push(test_client, context, r"**hello** \*literal\*")
    assert response.json() == {"result": "ok"}
    assert payload(bot) == {
        "group_id": 123456,
        "message": [
            {
                "type": "text",
                "data": {
                    "text": "*Title*\n\nhello *literal*\n\nAmiya · 20:34\nhttps://example.org/post"
                },
            }
        ],
    }
    req = bot.call_args.args[0]
    assert (
        req.method == "POST" and req.url == "http://onebot.test:3000/api/send_group_msg"
    )
    assert req.headers["authorization"] == "Bearer mock"
    assert bot.proxy == context["proxy"]["http"]
    assert req.extensions["timeout"]["connect"] == 10
    assert req.extensions["timeout"]["read"] == 17


@pytest.mark.parametrize(
    ("method", "public_url", "expected_file"),
    [
        (None, None, "base64://aW1hZ2U="),
        ("url", "https://example.org/image", "https://example.org/image"),
        (
            "file",
            "https://example.org/image",
            "file:///https://example.org/image",
        ),
    ],
)
async def test_private_image_send_methods(
    test_client, context, bot, method, public_url, expected_file
):
    context["instance_config"]["contact"] = {"id": 789, "private": True}
    if method:
        context["instance_config"]["image_send_method"] = method
    _, pic = add_image(test_client, context, public_url)
    response = await push(test_client, context, "before" + pic + "after")
    assert response.status_code == 200
    sent = payload(bot)
    assert sent["user_id"] == 789 and "group_id" not in sent
    assert bot.call_args.args[0].url.path == "/api/send_private_msg"
    assert "authorization" not in bot.call_args.args[0].headers
    first, image, newline, last = sent["message"]
    assert first["data"]["text"].endswith("before")
    assert image == {"type": "image", "data": {"file": expected_file}}
    assert newline == {"type": "text", "data": {"text": "\n"}}
    assert last["data"]["text"].startswith(
        "after\n\nAmiya · 20:34\nhttps://example.org/post"
    )


async def test_public_url_without_download_and_attachment(test_client, context, bot):
    context["instance_config"]["image_send_method"] = "url"
    url = "https://example.org/image?exp=1&sig=mock"
    key, pic = add_image(test_client, context, url)
    del test_client.host.files[key]
    key = test_client.host.add_file(b"document")
    context["files"][key] = test_client.host.info(key) | {
        "public_url": "https://example.org/doc"
    }
    response = await push(test_client, context, f"{pic}[报告](pushikoo://files/{key})")
    assert response.status_code == 200
    parts = payload(bot)["message"]
    assert parts[1]["data"]["file"] == url
    assert parts[2] == {"type": "text", "data": {"text": "\n"}}
    assert "报告\n\nAmiya · 20:34\nhttps://example.org/post" in parts[3]["data"]["text"]
    assert "附件：" not in parts[3]["data"]["text"]
    assert b"/host/files/" not in bot.call_args.args[0].content


@pytest.mark.parametrize("limit", [0, 1, 2])
async def test_limit_inserts_one_hint_and_skips_download(
    test_client, context, bot, limit
):
    context["instance_config"]["max_image_count"] = limit
    pictures = [add_image(test_client, context)[1] for _ in range(3)]
    key, missing = add_image(test_client, context)
    del test_client.host.files[key]
    response = await push(test_client, context, "".join(pictures) + missing + "end")
    assert response.status_code == 200
    parts = payload(bot)["message"]
    assert [s["type"] for s in parts] == ["text"] + ["image"] * limit + [
        "text",
        "text",
    ]
    assert parts[-2]["data"]["text"] == "(4 images in total)\n"
    assert parts[-1]["data"]["text"].startswith("end")


async def test_limit_keeps_legacy_equal_image_indexing(test_client, context, bot):
    context["instance_config"]["max_image_count"] = 1
    _, pic = add_image(test_client, context)
    response = await push(test_client, context, pic * 3 + "end")
    assert response.status_code == 200
    parts = payload(bot)["message"]
    assert [part["type"] for part in parts] == [
        "text",
        "image",
        "image",
        "image",
        "text",
        "text",
    ]
    assert parts[-2] == {"type": "text", "data": {"text": "\n"}}


async def test_negative_limit_keeps_legacy_no_hint_behavior(test_client, context, bot):
    context["instance_config"]["max_image_count"] = -1
    _, pic = add_image(test_client, context)
    response = await push(test_client, context, pic + "end")
    assert response.status_code == 200
    parts = payload(bot)["message"]
    assert [part["type"] for part in parts] == ["text", "text"]
    assert all("images in total" not in part["data"]["text"] for part in parts)


@pytest.mark.parametrize("method", ["url", "file"])
async def test_missing_public_url_degrades_to_text(test_client, context, bot, method):
    context["instance_config"]["image_send_method"] = method
    _, pic = add_image(test_client, context)
    response = await push(test_client, context, pic)
    assert response.json() == {"result": "ok"}
    assert {"type": "text", "data": {"text": "[图片：pic]"}} in payload(bot)["message"]


async def test_file_timeout_degrades_to_text(test_client, context, bot):
    _, pic = add_image(test_client, context)
    with patch("pushikoo_sdk.context.CallContext.download", side_effect=TimeoutError):
        response = await push(test_client, context, pic)
    assert response.json() == {"result": "ok"}
    assert {"type": "text", "data": {"text": "[图片：pic]"}} in payload(bot)["message"]


async def test_file_integrity_degrades_to_public_link(test_client, context, bot):
    key, pic = add_image(test_client, context, "https://example.org/img")
    context["files"][key]["sha256"] = "0" * 64
    response = await push(test_client, context, pic)
    assert response.json() == {"result": "ok"}
    assert {
        "type": "text",
        "data": {"text": "[图片：pic](https://example.org/img)"},
    } in payload(bot)["message"]


@pytest.mark.parametrize(
    "bad,code",
    [
        ({"bot": "missing"}, "unknown_bot"),
        ({"contact": {"id": "bad"}}, "invalid_contact"),
    ],
)
async def test_config_error(test_client, context, bot, bad, code):
    context["instance_config"].update(bad)
    response = await push(test_client, context)
    assert response.json()["code"] == code and not response.json()["retryable"]
    bot.assert_not_called()


@pytest.mark.parametrize(
    "error,code,retry",
    [
        (httpx.ConnectError, "onebot_connect", True),
        (httpx.ConnectTimeout, "onebot_connect", True),
        (httpx.WriteTimeout, "push_uncertain", False),
        (httpx.ReadTimeout, "push_uncertain", False),
        (httpx.ReadError, "push_uncertain", False),
        (TimeoutError, "push_uncertain", False),
    ],
)
async def test_transport_never_replays(test_client, context, bot, error, code, retry):
    bot.side_effect = error("hidden")
    response = await push(test_client, context)
    bot.assert_called_once()
    assert response.json()["code"] == code and response.json()["retryable"] is retry
    assert "hidden" not in response.text


@pytest.mark.parametrize(
    "status,body,code,retry",
    [
        (500, None, "push_uncertain", False),
        (503, None, "push_uncertain", False),
        (408, None, "push_uncertain", False),
        (429, None, "onebot_http", True),
        (400, None, "onebot_http", False),
        (401, None, "action_required", True),
        (403, None, "action_required", True),
        (
            200,
            {"status": "failed", "message": "权限不足 hidden"},
            "action_required",
            True,
        ),
        (
            200,
            {"status": "failed", "retcode": 1200, "wording": "请求超时 hidden"},
            "push_uncertain",
            False,
        ),
        (
            200,
            {"status": "failed", "retcode": 1408, "wording": "hidden"},
            "push_uncertain",
            False,
        ),
        (
            200,
            {"status": "failed", "retcode": 502, "wording": "hidden"},
            "push_uncertain",
            False,
        ),
        (
            200,
            {"status": "failed", "retcode": 429, "wording": "hidden"},
            "onebot_failed",
            True,
        ),
        (
            200,
            {"status": "failed", "retcode": 1429, "wording": "hidden"},
            "onebot_failed",
            True,
        ),
        (
            200,
            {"status": "failed", "retcode": 1, "wording": "限流 hidden"},
            "onebot_failed",
            True,
        ),
        (
            200,
            {"status": "failed", "message": "connection refused hidden"},
            "onebot_failed",
            True,
        ),
        (200, {"status": "failed", "retcode": 100}, "onebot_parameters", False),
        (200, {"status": "ok", "retcode": 1200}, "onebot_failed", False),
        (200, None, "push_uncertain", False),
    ],
)
async def test_rejection(test_client, context, bot, status, body, code, retry):
    bot.return_value = httpx.Response(status, json=body)
    response = await push(test_client, context)
    bot.assert_called_once()
    assert response.json()["code"] == code and response.json()["retryable"] is retry
    assert "hidden" not in response.text


@asynccontextmanager
async def _raw_onebot(handler):
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        server.close()
        await server.wait_closed()


async def _read_http_request(reader):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = await reader.read(4096)
        if not chunk:
            break
        data += chunk
    length = 0
    for line in data.split(b"\r\n"):
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1])
    header_end = data.find(b"\r\n\r\n") + 4
    while len(data) - header_end < length:
        chunk = await reader.read(4096)
        if not chunk:
            break
        data += chunk


async def test_real_transport_classification(test_client, context):
    import socket

    unused = socket.socket()
    unused.bind(("127.0.0.1", 0))
    refused_port = unused.getsockname()[1]
    unused.close()
    context["config"]["bots"]["amiya"].update(
        url=f"http://127.0.0.1:{refused_port}/api/",
        request_timeout_seconds=1,
    )
    response = await push(test_client, context)
    assert response.json()["code"] == "onebot_connect"
    assert response.json()["retryable"] is True

    async def accept_close(reader, writer):
        await _read_http_request(reader)
        writer.close()
        await writer.wait_closed()

    async def stall(reader, writer):
        await _read_http_request(reader)
        await asyncio.sleep(2)
        writer.close()
        await writer.wait_closed()

    async with _raw_onebot(accept_close) as port:
        context["config"]["bots"]["amiya"]["url"] = f"http://127.0.0.1:{port}/api/"
        response = await push(test_client, context)
    assert response.json()["code"] == "push_uncertain"
    assert response.json()["retryable"] is False

    async with _raw_onebot(stall) as port:
        context["config"]["bots"]["amiya"]["url"] = f"http://127.0.0.1:{port}/api/"
        response = await push(test_client, context)
    assert response.json()["code"] == "push_uncertain"
    assert response.json()["retryable"] is False


@pytest.mark.parametrize(
    ("body", "code", "retryable"),
    [
        (
            {"status": "failed", "message": "连接失败：timed out"},
            "push_uncertain",
            False,
        ),
        (
            {"status": "failed", "retcode": 1408, "message": "连接失败"},
            "push_uncertain",
            False,
        ),
        (
            {"status": "failed", "retcode": 500, "message": "连接失败"},
            "push_uncertain",
            False,
        ),
        (
            {"status": "failed", "retcode": 408, "message": "connection refused"},
            "push_uncertain",
            False,
        ),
        (
            {"status": "failed", "retcode": 429, "wording": "超时"},
            "onebot_failed",
            True,
        ),
        (
            {"status": "failed", "retcode": 1429, "message": "connection refused"},
            "onebot_failed",
            True,
        ),
        (
            {"status": "failed", "retcode": 1, "wording": "限流 timeout"},
            "onebot_failed",
            True,
        ),
        (
            {"status": "failed", "retcode": 1, "message": "连接失败"},
            "onebot_failed",
            True,
        ),
        (
            {"status": "failed", "retcode": 1, "message": "connection refused"},
            "onebot_failed",
            True,
        ),
    ],
)
async def test_reply_priority_when_multiple_categories_match(
    test_client, context, bot, body, code, retryable
):
    bot.return_value = httpx.Response(200, json=body)
    response = await push(test_client, context)
    assert response.json()["code"] == code
    assert response.json()["retryable"] is retryable


async def test_line_breaks_follow_markdown(test_client, context, bot):
    response = await push(test_client, context, "soft\nbreak\\\nhard\n\nnext")
    assert response.status_code == 200
    text = payload(bot)["message"][0]["data"]["text"]
    assert (
        text
        == "*Title*\n\nsoft break\nhard\n\nnext\n\nAmiya · 20:34\nhttps://example.org/post"
    )
