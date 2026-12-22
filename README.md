# pushikoo-pusher-onebot

[Pushikoo](https://github.com/Pushikoo/Pushikoo) pusher for QQ groups and private chats through the HTTP API of a [OneBot v11](https://github.com/botuniverse/onebot-11) implementation such as NapCat.

## Configuration

Plugin, for each entry in `bots`:

| Field | Default | Meaning |
|---|---|---|
| `url` | required | Base URL of the OneBot HTTP API, reachable from the plugin container |
| `token` | `null` | OneBot access token |
| `request_timeout_seconds` | `60` | Read and write timeout, at least 1 |

Instance:

| Field | Default | Meaning |
|---|---|---|
| `bot` | `bot0` | Name of an entry in `bots` |
| `contact.id` | sample ID | QQ or group number |
| `contact.private` | `false` | `true` for a private chat, `false` for a group |
| `image_send_method` | `base64` | See below |
| `max_image_count` | `15` | Images per message. The rest is replaced by the total number of images |

| `image_send_method` | Image passed to OneBot |
|---|---|
| `base64` | The image data |
| `url` | The signed public address of the host. Requires `public_base_url` in the system settings |
| `file` | `file:///` followed by the public address, for implementations that accept this form |

An image that is not available in the chosen form becomes text. The rest of the message is still sent.

## Errors

| Situation | Result |
|---|---|
| Token or permission rejected | `action_required` |
| No connection, rate limit | Retryable |
| Timeout, HTTP 5xx, unrecognized response | `push_uncertain`. Check the chat before resending |
| Invalid parameters and other rejections | Not retried |

## Deployment

Add the service to the Compose project of the [Pushikoo](https://github.com/Pushikoo/Pushikoo) host:

```yaml
services:
  onebot:
    image: ghcr.io/pushikoo/pushikoo-pusher-onebot:<version>
    restart: unless-stopped
    environment:
      PUSHIKOO_URL: http://pushikoo:8000
      PUSHIKOO_PLUGIN_URL: http://onebot:8000
      PUSHIKOO_JOIN_SECRET: ${PUSHIKOO_JOIN_SECRET}
```

`PUSHIKOO_JOIN_SECRET` is the registration secret of the host. The plugin registers itself; do not publish its port. The plugin keeps no state and needs no volume.

## Development

```sh
uv sync --locked
uv run ruff check && uv run ruff format --check
uv run pytest -q
docker build -t pushikoo-pusher-onebot:local .
```

Tests use the SDK's fake host and mocked HTTP responses. The mock server in `test/mock/` replaces OneBot. CI also runs the [conformance checker](https://github.com/Pushikoo/Pushikoo/blob/main/protocol/README.md#conformance-checker) against the image. A `vX.Y.Z` tag publishes the image and creates a GitHub release.
