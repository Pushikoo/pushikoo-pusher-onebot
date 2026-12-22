from asyncio import timeout
from datetime import UTC, datetime

import httpx
from pushikoo_sdk import ActionRequired, PluginError

from .config import Bot


def check_response(response: httpx.Response) -> None:
    # Don't echo upstream messages: some implementations include the request.
    status = response.status_code
    if status in (401, 403):
        raise ActionRequired("OneBot 鉴权失败或权限不足，请检查机器人 token 和发送权限")
    if not response.is_success:
        if status == 429:
            raise PluginError("onebot_http", f"OneBot HTTP {status}", retryable=True)
        if status == 408 or status >= 500:
            raise PluginError("push_uncertain", f"OneBot HTTP {status}")
        raise PluginError("onebot_http", f"OneBot HTTP {status}")
    try:
        result = response.json()
    except ValueError:
        result = None
    if not isinstance(result, dict) or not isinstance(result.get("status"), str):
        raise PluginError("push_uncertain", "OneBot 响应无效，请核实是否送达")

    code = result.get("retcode")
    if result.get("status") == "ok" and code in (None, 0):
        return
    if result.get("status") == "async" and code == 1:
        return  # OneBot v11 accepted the action for asynchronous processing.
    detail = " ".join(
        str(result.get(k, "")) for k in ("message", "wording", "msg")
    ).lower()
    if code in (401, 403, 1401, 1403) or any(
        word in detail
        for word in ("权限", "鉴权", "unauthorized", "forbidden", "permission denied")
    ):
        raise ActionRequired("OneBot 拒绝发送，请检查机器人 token 和发送权限")
    if code in (100, 400, 1400) or "参数" in detail or "invalid param" in detail:
        raise PluginError("onebot_parameters", "OneBot 拒绝请求，请检查目标和消息参数")
    suffix = f" (retcode={code})" if isinstance(code, int) else ""
    message = "OneBot 发送失败" + suffix
    rate_limited = code in (429, 1429) or "限流" in detail
    uncertain = (
        code in (408, 1408)
        or (isinstance(code, int) and 500 <= code < 600)
        or any(word in detail for word in ("超时", "timeout", "timed out"))
    )
    connection_failed = any(
        word in detail
        for word in ("连接失败", "connection failed", "connection refused")
    )
    if rate_limited:
        raise PluginError("onebot_failed", message, retryable=True)
    if uncertain:
        raise PluginError("push_uncertain", message)
    if connection_failed:
        raise PluginError("onebot_failed", message, retryable=True)
    raise PluginError("onebot_failed", message)


async def send(
    bot: Bot,
    *,
    private: bool,
    target: int,
    segments: list[dict],
    proxy: dict[str, str] | None,
    deadline: datetime,
) -> None:
    action, field = (
        ("send_private_msg", "user_id") if private else ("send_group_msg", "group_id")
    )
    headers = {"Authorization": f"Bearer {bot.token}"} if bot.token else {}
    remaining = (deadline - datetime.now(UTC)).total_seconds()
    if remaining <= 0:
        raise PluginError(
            "deadline_exceeded", "准备消息时已超过截止时间，未发送", retryable=True
        )
    try:
        url = httpx.URL(f"{bot.url.rstrip('/')}/{action}")
        if url.scheme not in ("http", "https") or not url.host:
            raise PluginError("invalid_config", "OneBot 需要 HTTP(S) 地址")
        async with (
            timeout(remaining),
            httpx.AsyncClient(
                proxy=(proxy or {}).get(url.scheme),
                trust_env=False,
                timeout=httpx.Timeout(bot.request_timeout_seconds, connect=10),
            ) as client,
        ):
            response = await client.post(
                url, headers=headers, json={field: target, "message": segments}
            )
    except (
        httpx.ConnectTimeout,
        httpx.PoolTimeout,
        httpx.ConnectError,
        httpx.ProxyError,
    ):
        raise PluginError("onebot_connect", "无法连接 OneBot", retryable=True) from None
    except (httpx.TimeoutException, TimeoutError):
        raise PluginError(
            "push_uncertain", "OneBot 推送超时，送达状态不确定，请核实后再手动重发"
        ) from None
    except (
        httpx.InvalidURL,
        httpx.UnsupportedProtocol,
        httpx.LocalProtocolError,
        ValueError,
    ):
        raise PluginError(
            "invalid_config", "请检查 OneBot 地址、token 或代理配置"
        ) from None
    except httpx.HTTPError:
        raise PluginError("push_uncertain", "OneBot 通信中断，请核实是否送达") from None
    check_response(response)
