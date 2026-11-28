from typing import Literal

from pydantic import BaseModel, Field

DEFAULT_WS_URL = "wss://ws.jwzhd.com/subscribe"
"""云湖官方 WebSocket 事件订阅地址"""


class YunHuConfig(BaseModel):
    """云湖适配器配置"""

    app_id: str = Field("")
    """机器人ID(可选)

    留空时会通过 token 调用官方 `bot/info` 接口自动获取。
    webhook 模式的上报地址为 `/yunhu/{app_id}`，启动日志中会打印实际地址；
    若启动时无法访问云湖接口，可手动填写以跳过自动获取。
    """
    token: str = Field("")
    """机器人Token"""
    use_stream: bool = Field(default=False)
    """是否使用流式回复"""
    connection_type: Literal["websocket", "webhook"] = Field(default="websocket")
    """事件接收方式

    - `websocket`(默认): 适配器主动连接云湖 WebSocket 订阅地址接收事件，无需公网地址
    - `webhook`: 云湖服务器主动 POST 到 `http(s)://{HOST}:{PORT}/yunhu/{app_id}`
    """
    ws_url: str = Field(default=DEFAULT_WS_URL)
    """WebSocket 订阅地址(不含 token)，一般无需修改"""
    reconnect_interval: float = Field(default=3.0)
    """WebSocket 断线重连初始间隔(秒)，连续失败时指数退避，最大 60 秒"""


class Config(BaseModel):

    yunhu_bots: list[YunHuConfig] = Field(default_factory=list)
    """云湖机器人配置列表"""
