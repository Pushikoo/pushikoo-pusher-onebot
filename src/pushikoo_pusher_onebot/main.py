import asyncio
import base64
import logging
from datetime import UTC, datetime
from importlib.metadata import version

from pushikoo_sdk import Message, PluginError, Pusher, create_app
from pushikoo_sdk.context import CallContext
from pushikoo_sdk.markdown import (
    Image,
    Text,
    escape,
    format_message,
    parser,
    split_images,
    walk,
)

from .api import send
from .config import AdapterConfig, InstanceConfig

logger = logging.getLogger(__name__)
type Context = CallContext[AdapterConfig, InstanceConfig]


def render(ctx: Context, message: Message) -> list[Text | Image]:
    # split_images preserves link labels, not their targets. Include attachment
    # URLs as text, never authenticated internal URLs or the session token.
    if ctx.files:
        links = []
        for token in walk(parser().parse(message.body)):
            if token.type == "link_open" and token.attrs["href"].startswith(
                "pushikoo://files/"
            ):
                url = ctx.public_url(token.attrs["href"])
                links.append("附件：" + (escape(url) if url else "无公网下载地址"))
        if links:
            message = message.model_copy(
                update={"body": "\n\n".join([message.body, *links])}
            )
    return split_images(format_message(message))


async def image_file(ctx: Context, uri: str, seconds: float) -> str:
    if ctx.instance_config.image_send_method == "url":
        if url := ctx.public_url(uri):
            return url
        logger.warning("图片没有 public_url，改用 base64 发送")
    # Legacy file mode cannot share a filesystem with OneBot across containers.
    remaining = (ctx.deadline - datetime.now(UTC)).total_seconds()
    try:
        async with asyncio.timeout(min(seconds, remaining)):
            data = await ctx.download(uri)
    except TimeoutError:
        raise PluginError(
            "file_timeout", "下载图片超时，未发送", retryable=True
        ) from None
    return "base64://" + base64.b64encode(data).decode("ascii")


async def build_segments(ctx: Context, message: Message, seconds: float) -> list[dict]:
    parts = render(ctx, message)
    total = sum(isinstance(part, Image) for part in parts)
    limit = max(0, ctx.instance_config.max_image_count)
    seen = 0
    cache = {}
    segments = []
    for part in parts:
        if isinstance(part, Text):
            # Mobile QQ consumes one newline immediately following an image.
            prefix = "\n" if segments and segments[-1]["type"] == "image" else ""
            segments.append({"type": "text", "data": {"text": prefix + part.text}})
            continue
        seen += 1
        if seen > limit:
            if seen == limit + 1:
                segments.append(
                    {"type": "text", "data": {"text": f"({total} images in total)\n"}}
                )
            continue
        if part.src not in cache:
            cache[part.src] = await image_file(ctx, part.src, seconds)
        segments.append({"type": "image", "data": {"file": cache[part.src]}})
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
