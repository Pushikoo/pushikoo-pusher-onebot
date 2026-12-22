"""Configuration form translations."""

DATA = {
    "plugin.bots": {
        "zh": {
            "title": "机器人列表",
            "description": "给每个 OneBot 机器人起一个别名，实例里填别名来选用；至少填写一个。",
        },
        "en": {
            "title": "Bots",
            "description": "Give each OneBot bot an alias and enter it in the instance "
            "to use it; at least one is required.",
        },
        "ja": {
            "title": "ボット一覧",
            "description": "OneBot ボットごとに別名を付け、インスタンスにその別名を入力して使います。少なくとも 1 つ必要です。",
        },
    },
    "plugin.$defs.Bot": {
        "zh": {"title": "机器人", "description": "一组 OneBot HTTP API 连接配置。"},
        "en": {
            "title": "Bot",
            "description": "Connection settings for one OneBot HTTP API bot.",
        },
        "ja": {
            "title": "ボット",
            "description": "1 つの OneBot HTTP API ボットの接続設定です。",
        },
    },
    "plugin.bots.*.url": {
        "zh": {
            "title": "API 地址",
            "description": "OneBot v11 HTTP API 根地址（如 "
            "`http://onebot.example.com:3000`），插件容器要能访问；不要带具体接口路径，必填。",
        },
        "en": {
            "title": "API URL",
            "description": "OneBot v11 HTTP API base URL reachable from the "
            "plugin container (for example "
            "`http://onebot.example.com:3000`). Required; do not "
            "include action paths.",
        },
        "ja": {
            "title": "API URL",
            "description": "プラグインコンテナから到達できる OneBot v11 HTTP API "
            "のルートアドレス（例：`http://onebot.example.com:3000`）を入力します。必須です。アクションパスは含めないでください。",
        },
    },
    "plugin.bots.*.token": {
        "zh": {
            "title": "访问令牌",
            "description": "填写 OneBot 的 Access Token；未启用鉴权时留空。",
        },
        "en": {
            "title": "Access token",
            "description": "OneBot Access Token; leave empty when "
            "authentication is disabled.",
        },
        "ja": {
            "title": "アクセストークン",
            "description": "OneBot の Access Token "
            "を入力します。認証を無効にしている場合は空欄にします。",
        },
    },
    "plugin.bots.*.request_timeout_seconds": {
        "zh": {
            "title": "请求超时（秒）",
            "description": "OneBot 请求的读写超时（秒），最小 `1`，默认 `60`。",
        },
        "en": {
            "title": "Request timeout (seconds)",
            "description": "Read and write timeout for "
            "OneBot requests in seconds; "
            "minimum `1`, default `60`.",
        },
        "ja": {
            "title": "リクエストタイムアウト（秒）",
            "description": "OneBot リクエストの読み書きタイムアウト（秒）です。最小 "
            "`1`、既定 `60` です。",
        },
    },
    "instance.bot": {
        "zh": {
            "title": "机器人别名",
            "description": "填写插件级机器人列表中的别名，默认 `bot0`；别名不存在时推送失败。",
        },
        "en": {
            "title": "Bot alias",
            "description": "Enter the alias from the plugin-level bot list; defaults "
            "to `bot0`. Pushes fail if the alias does not exist.",
        },
        "ja": {
            "title": "ボット別名",
            "description": "プラグイン設定のボット一覧にある別名を入力します。既定は `bot0` "
            "です。別名がない場合は送信に失敗します。",
        },
    },
    "instance.contact": {
        "zh": {
            "title": "联系人",
            "description": "填写发送目标：QQ 号或群号，以及私聊或群聊。",
        },
        "en": {
            "title": "Contact",
            "description": "Delivery target: a QQ or group number, and whether to "
            "send privately or to a group.",
        },
        "ja": {
            "title": "連絡先",
            "description": "送信先の QQ 番号またはグループ番号と、個人チャットかグループかを設定します。",
        },
    },
    "instance.$defs.Contact": {
        "zh": {"title": "联系人", "description": "群号或 QQ 号，以及发送方式。"},
        "en": {
            "title": "Contact",
            "description": "Group or QQ number and delivery mode.",
        },
        "ja": {
            "title": "連絡先",
            "description": "グループ番号または QQ 番号と送信方式です。",
        },
    },
    "instance.contact.id": {
        "zh": {
            "title": "QQ 号或群号",
            "description": "接收消息的 QQ 号或群号，默认值只是示例，请改成自己的；必须能转为数字。",
        },
        "en": {
            "title": "QQ or group ID",
            "description": "QQ or group number to receive messages. The "
            "default is only an example, please replace it with "
            "your own; it must be numeric.",
        },
        "ja": {
            "title": "QQ 番号またはグループ番号",
            "description": "メッセージを受け取る QQ "
            "番号またはグループ番号です。既定値は例なので、ご自身の値に変更してください。数値である必要があります。",
        },
    },
    "instance.contact.private": {
        "zh": {
            "title": "私聊",
            "description": "开启时发送到私聊，关闭时发送到群聊；默认关闭。",
        },
        "en": {
            "title": "Send privately",
            "description": "Sends to a private chat when enabled and to a "
            "group when disabled. Off by default.",
        },
        "ja": {
            "title": "個人チャット",
            "description": "有効にすると個人チャットへ、無効にするとグループへ送信します。既定は無効です。",
        },
    },
    "instance.image_send_method": {
        "zh": {
            "title": "图片发送方式",
            "description": "`base64` 下载后以 Base64 发送，`url` "
            "直接发送公开图片地址，`file` 发送 `file:///` 加公开地址；默认 "
            "`base64`。`url` 和 `file` "
            "要求图片有公网地址，否则只发送文字说明。",
        },
        "en": {
            "title": "Image sending method",
            "description": "`base64` downloads and sends Base64 data, "
            "`url` sends the public image URL, and "
            "`file` sends `file:///` plus the public "
            "URL. Defaults to `base64`. `url` and `file` "
            "require the image to have a public URL; "
            "otherwise only a text note is sent.",
        },
        "ja": {
            "title": "画像送信方式",
            "description": "`base64` はダウンロードして Base64 で送信し、`url` は公開画像 "
            "URL を直接送信し、`file` は `file:///` に公開 URL "
            "を付けて送信します。既定は `base64` です。`url` と `file` "
            "は画像の公開 URL が必要で、ない場合は文字の説明だけを送信します。",
        },
    },
    "instance.max_image_count": {
        "zh": {
            "title": "最大图片数",
            "description": "单条消息最多发送的图片数量，默认 "
            "`15`；超出时跳过后续图片并提示总图片数，后续文字保留，设为 `0` 只提示总数。",
        },
        "en": {
            "title": "Maximum images",
            "description": "Maximum images per message; defaults to `15`. "
            "Extra images are skipped with one total-count "
            "hint while later text is kept; `0` only shows "
            "the total hint.",
        },
        "ja": {
            "title": "最大画像数",
            "description": "1 通のメッセージで送る画像の最大数で、既定は `15` "
            "です。超えた画像はスキップして合計数の案内を出し、後続のテキストは残します。`0` "
            "の場合は案内だけを表示します。",
        },
    },
}


def extra(path: str) -> dict:
    return {"x-i18n": DATA[path]}
