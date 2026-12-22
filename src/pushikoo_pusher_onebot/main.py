import asyncio
import base64
import logging
from datetime import UTC, datetime
from importlib.metadata import version

import httpx
from pushikoo_sdk import Message, PluginError, Pusher, create_app
from pushikoo_sdk.context import CallContext
from pushikoo_sdk.markdown import Image, Text, format_message, split_images

from .api import send
from .config import AdapterConfig, InstanceConfig

logger = logging.getLogger(__name__)
type Context = CallContext[AdapterConfig, InstanceConfig]


def render(ctx: Context, message: Message) -> list[Text | Image]:
    return split_images(format_message(message, timezone=ctx.timezone))


def usable_url(value: str | None) -> bool:
    try:
        parsed = httpx.URL(value) if value else None
    except (TypeError, ValueError):
        return False
    return bool(parsed and parsed.scheme in ("http", "https") and parsed.host)


async def image_file(ctx: Context, uri: str, seconds: float) -> str:
    method = ctx.instance_config.image_send_method
    if method in ("url", "file"):
        url = ctx.public_url(uri)
        if not usable_url(url):
            raise PluginError("image_unavailable", "图片没有有效的公网地址")
        return url if method == "url" else "file:///" + url

    remaining = (ctx.deadline - datetime.now(UTC)).total_seconds()
    try:
        async with asyncio.timeout(min(seconds, remaining)):
            data = await ctx.download(uri)
    except TimeoutError:
        raise PluginError(
            "file_timeout", "下载图片超时，未发送", retryable=True
        ) from None
    return "base64://" + base64.b64encode(data).decode("ascii")


def image_fallback(ctx: Context, part: Image) -> str:
    description = "图片：" + (part.alt.strip() or "无说明")
    try:
        url = ctx.public_url(part.src)
    except PluginError:
        url = part.src
    if usable_url(url):
        return f"[{description}]({url})"
    return f"[{description}]"


async def build_segments(ctx: Context, message: Message, seconds: float) -> list[dict]:
    parts = render(ctx, message)
    images = [part for part in parts if isinstance(part, Image)]
    limit = ctx.instance_config.max_image_count
    segments = []
    for part in parts:
        if isinstance(part, Text):
            # Mobile QQ consumes one newline immediately following an image.
            if segments and segments[-1]["type"] == "image":
                segments.append({"type": "text", "data": {"text": "\n"}})
            segments.append({"type": "text", "data": {"text": part.text}})
            continue
        image_index = images.index(part)
        if image_index + 1 > limit:
            if image_index + 1 == limit + 1:
                segments.append(
                    {
                        "type": "text",
                        "data": {"text": f"({len(images)} images in total)\n"},
                    }
                )
            continue
        try:
            file = await image_file(ctx, part.src, seconds)
        except PluginError as error:
            logger.warning("图片发送降级为文字：%s", error.error.code)
            segments.append(
                {"type": "text", "data": {"text": image_fallback(ctx, part)}}
            )
        else:
            segments.append({"type": "image", "data": {"file": file}})
    return segments


class OneBot(Pusher):
    name = "pushikoo-pusher-onebot"
    version = version(name)
    config_model = AdapterConfig
    instance_config_model = InstanceConfig
    default_timeout_seconds = 120

    async def push(self, ctx: Context, message: Message) -> None:
        instance = ctx.instance_config
        bot = ctx.config.bots.get(instance.bot)
        if bot is None:
            raise PluginError("unknown_bot", "bot 未匹配任何已配置的机器人")
        try:
            target = int(instance.contact.id)
        except ValueError:
            raise PluginError(
                "invalid_contact", "contact.id 必须为 QQ 号或群号"
            ) from None
        segments = await build_segments(ctx, message, bot.request_timeout_seconds)
        await send(
            bot,
            private=instance.contact.private,
            target=target,
            segments=segments,
            proxy=ctx.proxy,
            deadline=ctx.deadline,
        )


app = create_app(OneBot())
