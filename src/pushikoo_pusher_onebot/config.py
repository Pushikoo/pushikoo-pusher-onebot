from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .i18n import extra


class Bot(BaseModel):
    model_config = ConfigDict(json_schema_extra=extra("plugin.$defs.Bot"))
    url: str = Field(
        description="OneBot v11 HTTP API 根地址，如 http://napcat:3000",
        json_schema_extra=extra("plugin.bots.*.url"),
    )
    token: str | None = Field(
        None,
        repr=False,
        json_schema_extra={
            **extra("plugin.bots.*.token"),
            "writeOnly": True,
        },
        description="OneBot Access Token，未启用鉴权时留空",
    )
    request_timeout_seconds: float = Field(
        60,
        ge=1,
        description="请求超时（秒）",
        json_schema_extra=extra("plugin.bots.*.request_timeout_seconds"),
    )


class Contact(BaseModel):
    model_config = ConfigDict(json_schema_extra=extra("instance.$defs.Contact"))
    id: str | int = Field(
        description="QQ 号或群号",
        json_schema_extra=extra("instance.contact.id"),
    )
    private: bool = Field(
        False,
        description="私聊（关闭时发到群聊）",
        json_schema_extra=extra("instance.contact.private"),
    )


class AdapterConfig(BaseModel):
    bots: dict[str, Bot] = Field(
        description="按别名索引的 OneBot 机器人",
        json_schema_extra=extra("plugin.bots"),
    )


class InstanceConfig(BaseModel):
    bot: str = Field(
        "bot0",
        description="机器人别名",
        json_schema_extra=extra("instance.bot"),
    )
    contact: Contact = Field(
        default_factory=lambda: Contact(id="123456"),
        json_schema_extra=extra("instance.contact"),
    )
    image_send_method: Literal["url", "base64", "file"] = Field(
        "base64",
        description="图片发送方式，与旧版 url/base64/file 语义一致",
        json_schema_extra=extra("instance.image_send_method"),
    )
    max_image_count: int = Field(
        15,
        description="单条消息最多发送的图片数",
        json_schema_extra=extra("instance.max_image_count"),
    )
