# 配置项说明

`nonebot-adapter-yunhu` 适配器的所有配置都在 Nonebot 的配置文件(一般是`.env.prod`或`.env.dev`)中完成。

本页将详细介绍每个配置项的含义和用法。

## 基础设置

### 机器人配置列表 (`yunhu_bots`)

这是适配器的核心配置，它允许您同时管理一个或多个云湖机器人。

`yunhu_bots` 是一个列表，列表中的每一个字典都代表一个独立的机器人实例。您可以通过键入新的字典来配置多个机器人。

对于列表中的每一个字典，您需要配置以下字段：

- **`token`**: (`str`)
  - **描述**: 填写您在云湖平台获取的机器人 **Token**。请妥善保管，不要泄露。
  - **必填**: 是

- **`connection_type`**: (`"websocket"` | `"webhook"`)
  - **描述**: 事件接收方式。
    - `websocket`: 适配器主动连接云湖 WebSocket 订阅地址接收事件，**无需公网地址**。
    - `webhook`: 云湖服务器主动 POST 事件到 `http(s)://{HOST}:{PORT}/yunhu/{app_id}`，需要公网地址。
  - **默认值**: `websocket`
  - **必填**: 否

- **`app_id`**: (`str`)
  - **描述**: 机器人的 **ID**。留空时适配器会在启动时通过 `token` 调用官方 `bot/info` 接口自动获取。
  - **必填**: 否
  - **提示**: webhook 模式下若启动时无法访问云湖接口，可手动填写以跳过自动获取。填写后会校验其与 `token` 对应的机器人是否一致。

- **`use_stream`**: (`bool`)
  - **描述**: 是否使用流式 API 调用（仅 `text` / `markdown` 消息）。
  - **默认值**: `false`
  - **必填**: 否

- **`ws_url`**: (`str`)
  - **描述**: WebSocket 订阅地址，`token` 会自动拼接到查询参数中，一般无需修改。
  - **默认值**: `wss://ws.jwzhd.com/subscribe`
  - **必填**: 否

- **`reconnect_interval`**: (`float`)
  - **描述**: WebSocket 断线重连的初始间隔（秒）。连续失败时间隔翻倍，最大 60 秒；Token 无效（HTTP 401）时不再重连。
  - **默认值**: `3.0`
  - **必填**: 否

::: warning 从 0.1.x 升级
自 `0.2.0` 起 `connection_type` 默认值为 `websocket`。

如果您仍希望使用 webhook，请在配置中显式添加 `"connection_type": "webhook"`，否则适配器将改为使用 WebSocket 接收事件。
:::

## 进阶设置

### API 调用超时时间 (`API_TIMEOUT`)

::: warning
这是 Nonebot 的内置配置，若不了解请勿修改
:::

- **`API_TIMEOUT`**: (`int`)
  - **描述**: API 调用的超时时间（秒）。
  - **默认值**: `30`
  - **步长**: 1 秒

### 监听地址 (`HOST`)

::: tip
以下 `HOST` / `PORT` 仅在 **webhook 模式** 下需要配置，WebSocket 模式无需监听端口。
:::

::: warning
webhook 模式下必须是 `0.0.0.0` , 否则将无法接收云湖消息
:::

- **`HOST`**: (`IPvAnyAddress`)
  - **描述**: 监听地址。
  - **默认值**: `127.0.0.1`
  - **必填**: 否

::: warning
注意，这个配置会让你的bot对公网开放。

如果你还有其他适配器正在工作，请设置认证以免被入侵

比如 `onebot` 适配器需设置 `ONEBOT_V11_ACCESS_TOKEN`/`ONEBOT_V12_ACCESS_TOKEN` 来确保安全
:::

### 监听端口 (`PORT`)

- **`PORT`**: (`int`1 ~ 65535)
  - **描述**: 监听端口。
  - **默认值**: `8080`
  - **必填**: 否

### 命令起始符 (`COMMAND_START`)

- **`COMMAND_START`**: (`str`)

  - **描述**: 命令起始符,只有以这个开头的消息才会被 Nonebot 处理。
  - **默认值**: `["/"]`
  - **必填**: 否
  - **提示**: 默认值是 `["/"]`，表示以 `/` 开头的消息会被处理。如果你不想要命令起始符，请将此字段设置为空 `[""]`。

::: tip
更多配置项请查看 [内置配置项](https://nonebot.dev/docs/appendices/config#%E5%86%85%E7%BD%AE%E9%85%8D%E7%BD%AE%E9%A1%B9)
:::

## 示例配置

### WebSocket 模式（默认，推荐）

```dotenv
YUNHU_BOTS = '[{
    "token": "xxx"
}
]
'

COMMAND_START=[""] # 空命令起始符

LOG_LEVEL=INFO # 日志等级，默认即为 INFO

DRIVER=~httpx+~websockets # 驱动器, 需选择 HTTP 客户端驱动器 和 WebSocket 客户端驱动器
# 如果你不明白这是什么意思，请使用 `~httpx+~websockets`
```

### Webhook 模式

```dotenv
YUNHU_BOTS = '[{
    "token": "xxx",
    "connection_type": "webhook",
    "use_stream": true
}
]
'

COMMAND_START=[""] # 空命令起始符

LOG_LEVEL=INFO # 日志等级，默认即为 INFO

HOST=0.0.0.0 # 必须为这个值
PORT=11163 # 自定义的端口，默认为 8080
DRIVER=~fastapi+~httpx # 驱动器, 需选择 ASGI 服务端驱动器 和 HTTP 客户端驱动器
# 如果你不明白这是什么意思，请使用 `~fastapi+~httpx`
```

### 混合使用

不同机器人可以分别使用不同的接收方式，此时驱动器需同时满足两者：

```dotenv
YUNHU_BOTS = '[
    {"token": "token_a"},
    {"token": "token_b", "connection_type": "webhook"}
]
'

HOST=0.0.0.0
PORT=8080
DRIVER=~fastapi+~httpx+~websockets
```
