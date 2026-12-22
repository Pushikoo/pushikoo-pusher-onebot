# pushikoo-pusher-onebot

Pushikoo HTTP 协议 1.0.0 的 OneBot v11 推送插件，支持群聊和私聊。只使用 HTTP API，不需要 WebSocket、共享图片目录或持久数据卷。

## 部署

在主程序的 Compose 内网加入以下服务。`PUSHIKOO_JOIN_SECRET` 与主程序共用，和 OneBot 的 Access Token 是两种不同的凭据。插件只运行一个 worker，不需要映射宿主机端口。

```yaml
services:
  onebot:
    image: ghcr.io/pushikoo/pushikoo-pusher-onebot:rewrite
    restart: unless-stopped
    environment:
      PUSHIKOO_URL: http://pushikoo:8000
      PUSHIKOO_PLUGIN_URL: http://onebot:8000
      PUSHIKOO_JOIN_SECRET: ${PUSHIKOO_JOIN_SECRET}
```

## 配置

注册名仍为 `pushikoo-pusher-onebot`。旧插件和实例配置的字段名、嵌套结构、枚举值不变。下面是示例，并非线上配置值。

**插件级**：用 `bots` 按别名配置机器人。每个 `url` 必填，是从插件容器可访问的 OneBot HTTP API 根地址，不含动作名。`token` 可省略或为 `null`，设值时通过 `Authorization: Bearer …` 发送，并在 Schema 中标为 `writeOnly`。`request_timeout_seconds` 默认 60 秒，最小 1 秒。

```json
{"bots":{"amiya":{"url":"http://napcat:3000","token":null,"request_timeout_seconds":60}}}
```

**实例级**（例如 `AmiyaToLangwo`）：`bot` 引用上面的别名，默认 `bot0`。`contact.id` 是群号或 QQ 号，接受字符串或整数，发送时转为整数。默认目标是 `{"id":"123456","private":false}`，使用前请核实。`private: false` 调用 `send_group_msg`，`true` 调用 `send_private_msg`。

```json
{
  "bot": "amiya",
  "contact": {"id": "123456", "private": false},
  "image_send_method": "base64",
  "max_image_count": 15
}
```

## 消息和图片

SDK 默认模板添加标题、作者、带时区的时间和原文链接。Markdown 正文按图片位置拆成 OneBot 纯文字段和图片段；图片后接文字时，和旧版一样先插入一个独立的换行文字段，兼容手机 QQ。

| `image_send_method` | 发送方式 |
| --- | --- |
| `base64`（默认） | SDK 从 `context.files` 的 `internal_url` 鉴权下载、校验长度和摘要，再转为 `base64://…`。 |
| `url` | 和旧版一样直接把图片地址交给 OneBot；新协议下使用对应文件的签名 `public_url`。 |
| `file` | 和旧版一样发送 `file:///` 加图片地址；新协议下图片地址取对应文件的签名 `public_url`。这仍只适用于 OneBot 能理解该 URI 的部署。 |

图片没有可用公网地址、下载失败、超时或完整性校验失败时，单张图片会降级为 `[图片：说明](原地址)`；没有合法原地址时降级为 `[图片：说明]`，其余内容仍会发送。

`max_image_count` 默认 15，并沿用旧版按图片元素查找首次索引的行为：通常只发送前 N 张，在首张超限图片处提示一次 `(总数 images in total)`，保留后续文字；内容完全相同的重复图片会命中第一次出现的位置。设为 0 只提示总数，不发图片；负数沿用旧版行为，不发图片也不提示。

## 超时与失败

OneBot 请求按协议使用 `context.proxy`，连接超时 10 秒，读写超时采用机器人配置。下载图片由 SDK 直连主程序，同时受 SDK 超时、机器人配置和调用截止时间约束。所有图片准备完成后只发起一次推送。

- 连接失败、连接超时、HTTP 5xx、限流和 OneBot 明确返回的临时失败标为可重试。
- 参数错误不可重试。鉴权失败或权限不足返回 `action_required`，请检查机器人配置和发送权限。插件没有登录页面。
- 推送中读写超时或超过调用截止时间时，消息可能已送达，返回 `push_uncertain`、`retryable: false`。请先核实再手动重发，插件不自动重发。

## 本地验证和发布

```bash
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest -q
docker build -t pushikoo-pusher-onebot:local .
```

单元测试使用 SDK 假宿主和 `httpx.MockTransport`。[镜像工作流](.github/workflows/image.yml) 在 `rewrite` 推送时运行单元测试、构建镜像，在 `pushikoo-test` 网络中启动[独立的 mock OneBot](test/mock/compose.yaml)，使用[测试配置](test/mock/fixture.json) 和 P1 checker 的 `--allow-push` 完成一次 HTTP 投递。不要将测试目标改为真实 NapCat。通过后发布 GHCR 的 `:rewrite` 和 `:sha-<提交前七位>` 标签，不发布 PyPI。
