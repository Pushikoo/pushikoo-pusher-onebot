import json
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
                    "text": "*Title*\nAmiya · 12-21 12:34 +0000\nhello *literal*\n原文：https://example.org/post"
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


@pytest.mark.parametrize("method", [None, "file", "url"])
async def test_private_base64(test_client, context, bot, caplog, method):
    context["instance_config"]["contact"] = {"id": 789, "private": True}
    if method:
        context["instance_config"]["image_send_method"] = method
    _, pic = add_image(test_client, context)
    response = await push(test_client, context, "before" + pic + "after")
    assert response.status_code == 200
    sent = payload(bot)
    assert sent["user_id"] == 789 and "group_id" not in sent
    assert bot.call_args.args[0].url.path == "/api/send_private_msg"
    assert "authorization" not in bot.call_args.args[0].headers
    first, image, last = sent["message"]
    assert first["data"]["text"].endswith("before")
    assert image == {"type": "image", "data": {"file": "base64://aW1hZ2U="}}
    assert last["data"]["text"].startswith("\nafter\n原文：")
    assert ("public_url" in caplog.text) == (method == "url")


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
    _, image, last = payload(bot)["message"]
    assert image["data"]["file"] == url
    assert "报告\n附件：https://example.org/doc" in last["data"]["text"]
    assert b"/host/files/" not in bot.call_args.args[0].content


@pytest.mark.parametrize("limit", [0, 1, 2])
async def test_limit_counts_occurrences_and_skips_download(
    test_client, context, bot, limit
):
    context["instance_config"]["max_image_count"] = limit
    _, pic = add_image(test_client, context)
    key, missing = add_image(test_client, context)
    del test_client.host.files[key]
    response = await push(test_client, context, pic * 3 + missing + "end")
    assert response.status_code == 200
    parts = payload(bot)["message"]
    assert [s["type"] for s in parts] == ["text"] + ["image"] * limit + ["text", "text"]
    assert parts[-2]["data"]["text"] == "(4 images in total)\n"
    assert parts[-1]["data"]["text"].startswith("end")


async def test_file_timeout_before_delivery(test_client, context, bot):
    _, pic = add_image(test_client, context)
    with patch("pushikoo_sdk.context.CallContext.download", side_effect=TimeoutError):
        response = await push(test_client, context, pic)
    assert response.json()["code"] == "file_timeout" and response.json()["retryable"]
    bot.assert_not_called()


async def test_file_integrity_prevents_delivery(test_client, context, bot):
    key, pic = add_image(test_client, context, "https://example.org/img")
    context["files"][key]["sha256"] = "0" * 64
    response = await push(test_client, context, pic)
    assert response.json()["code"] == "file_integrity"
    bot.assert_not_called()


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
        (500, None, "onebot_http", True),
        (503, None, "onebot_http", True),
        (429, None, "onebot_http", True),
        (400, None, "onebot_http", False),
        (401, None, "action_required", False),
        (403, None, "action_required", False),
        (
            200,
            {"status": "failed", "message": "权限不足 hidden"},
            "action_required",
            False,
        ),
        (
            200,
            {"status": "failed", "retcode": 1200, "wording": "请求超时 hidden"},
            "onebot_failed",
            True,
        ),
        (200, {"status": "failed", "retcode": 100}, "onebot_parameters", False),
        (200, {"status": "ok", "retcode": 1200}, "onebot_failed", False),
        (200, None, "onebot_response", False),
    ],
)
async def test_rejection(test_client, context, bot, status, body, code, retry):
    bot.return_value = httpx.Response(status, json=body)
    response = await push(test_client, context)
    bot.assert_called_once()
    assert response.json()["code"] == code and response.json()["retryable"] is retry
    assert "hidden" not in response.text
