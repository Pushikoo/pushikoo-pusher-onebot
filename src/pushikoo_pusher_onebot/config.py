from typing import Literal

from pydantic import BaseModel, Field


class Bot(BaseModel):
    url: str = Field(description="OneBot v11 HTTP API 根地址，如 http://napcat:3000")
    token: str | None = Field(
        None,
        repr=False,
        json_schema_extra={"writeOnly": True},
        description="OneBot Access Token，未启用鉴权时留空",
    )
    request_timeout_seconds: float = Field(60, ge=1, description="请求超时（秒）")


class Contact(BaseModel):
    id: str | int = Field(description="QQ 号或群号")
    private: bool = Field(False, description="私聊（关闭时发到群聊）")


class AdapterConfig(BaseModel):
    bots: dict[str, Bot] = Field(description="按别名索引的 OneBot 机器人")


class InstanceConfig(BaseModel):
    bot: str = Field("bot0", description="机器人别名")
    contact: Contact = Field(default_factory=lambda: Contact(id="123456"))
    image_send_method: Literal["url", "base64", "file"] = Field(
        "base64", description="url 使用公网签名地址；无地址时及旧 file 模式使用 base64"
    )
    max_image_count: int = Field(15, description="单条消息最多发送的图片数")
