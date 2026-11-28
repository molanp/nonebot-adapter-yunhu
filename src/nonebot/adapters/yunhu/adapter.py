import asyncio
import inspect
import json
import urllib.parse
import urllib.request
from collections import deque
from contextlib import suppress
from typing import Any, Optional
from typing_extensions import override

from pygtrie import StringTrie

from nonebot import get_plugin_config
from nonebot.adapters import Adapter as BaseAdapter
from nonebot.compat import type_validate_python
from nonebot.drivers import (
    URL,
    ASGIMixin,
    Driver,
    HTTPClientMixin,
    HTTPServerSetup,
    Request,
    Response,
    Timeout,
    WebSocket,
    WebSocketClientMixin,
)
from nonebot.exception import WebSocketClosed
from nonebot.log import logger
from nonebot.utils import escape_tag

from . import event
from .bot import Bot
from .config import Config, YunHuConfig
from .event import Event
from .exception import (
    ApiNotAvailable,
    YunHuAdapterException,
    NetworkError,
    ActionFailed,
)
from .models import BotInfo, OpenBotInfo, OpenBotInfoData

API_BASE = "https://chat-go.jwzhd.com"
EVENT_CACHE_SIZE = 2048
"""事件去重缓存大小"""
MAX_RECONNECT_INTERVAL = 60.0
"""WebSocket 最大重连间隔(秒)"""


def _mask(token: str) -> str:
    return f"{token[:4]}****{token[-4:]}" if len(token) > 8 else "****"


def _is_unauthorized(e: BaseException) -> bool:
    """判断 WebSocket 握手是否因 token 无效被拒绝(HTTP 401)"""
    exc: Optional[BaseException] = e
    while exc is not None:
        if getattr(exc, "status", None) == 401:
            return True
        response = getattr(exc, "response", None)
        if getattr(response, "status_code", None) == 401:
            return True
        if "HTTP 401" in str(exc):
            return True
        exc = exc.__cause__
    return False


class Adapter(BaseAdapter):
    # init all event models
    event_models: StringTrie = StringTrie(separator=".")
    """所有事件模型索引"""

    for model_name in dir(event):
        model = getattr(event, model_name)
        if not inspect.isclass(model) or not issubclass(model, Event):
            continue
        event_models["." + model.__event__] = model

    @override
    def __init__(self, driver: Driver, **kwargs: Any):
        super().__init__(driver, **kwargs)
        self.configs: Config = get_plugin_config(Config)
        """云湖适配器配置"""
        self.tasks: set["asyncio.Task"] = set()
        """事件处理任务"""
        self.ws_tasks: set["asyncio.Task"] = set()
        """WebSocket 连接任务"""
        self.bot_apps: dict[str, YunHuConfig] = {}
        """webhook 模式: app_id -> 配置"""
        self._webhook_configs: list[YunHuConfig] = []
        self._ws_configs: list[YunHuConfig] = []
        self._event_id_queue: deque[tuple[str, str]] = deque(maxlen=EVENT_CACHE_SIZE)
        self._event_id_set: set[tuple[str, str]] = set()
        self.setup()

    @classmethod
    @override
    def get_name(cls) -> str:
        """适配器名称: `YunHu`"""
        return "YunHu"

    def setup(self) -> None:
        if not isinstance(self.driver, HTTPClientMixin):
            raise RuntimeError(
                f"Current driver {self.config.driver} "
                "doesn't support http client requests!"
                f"{self.get_name()} Adapter needs a HTTPClient Driver to work."
            )

        seen_tokens: set[str] = set()
        for yhc in self.configs.yunhu_bots:
            if not yhc.token:
                logger.warning(f"缺少配置项 token, 已跳过: app_id={yhc.app_id or '(未填写)'}")
                continue
            if yhc.token in seen_tokens:
                logger.warning(f"重复的机器人配置, 已跳过: token={_mask(yhc.token)}")
                continue
            seen_tokens.add(yhc.token)
            if yhc.connection_type == "websocket":
                self._ws_configs.append(yhc)
                continue
            # webhook 路由需在注册适配器时确定, 未填写 app_id 时同步通过 token 获取
            if not yhc.app_id:
                bot_id = self._resolve_app_id_sync(yhc.token)
                if not bot_id:
                    continue
                yhc.app_id = bot_id
            if any(c.app_id == yhc.app_id for c in self._webhook_configs):
                logger.warning(f"重复的机器人配置, 已跳过: app_id={yhc.app_id}")
                continue
            self._webhook_configs.append(yhc)

        if self._webhook_configs and not isinstance(self.driver, ASGIMixin):
            raise RuntimeError(
                f"Current driver {self.config.driver} "
                "doesn't support reverse connections!"
                f"{self.get_name()} Adapter needs a ASGI Driver to work in webhook mode."
            )
        if self._ws_configs and not isinstance(self.driver, WebSocketClientMixin):
            raise RuntimeError(
                f"Current driver {self.config.driver} "
                "doesn't support websocket client connections!"
                f"{self.get_name()} Adapter needs a WebSocketClient Driver "
                "(e.g. ~websockets or ~aiohttp) to work in websocket mode."
            )

        for yhc in self._webhook_configs:
            setup = HTTPServerSetup(
                URL(f"/yunhu/{yhc.app_id}"),
                "POST",
                self.get_name(),
                self._handle_http,
            )
            self.setup_http_server(setup)
            self.bot_apps[yhc.app_id] = yhc

        self.on_ready(self.startup)
        self.driver.on_shutdown(self.shutdown)

    def _resolve_app_id_sync(self, token: str) -> Optional[str]:
        """
        同步调用官方 `bot/info` 接口, 通过 token 获取机器人ID。

        仅用于 webhook 模式在注册路由前确定 `/yunhu/{app_id}`,
        此时事件循环尚未启动, 无法使用驱动器的异步 HTTP 客户端。
        """
        url = f"{self.get_api_url('bot/info')}?{urllib.parse.urlencode({'token': token})}"
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            logger.error(
                f"通过 token={_mask(token)} 获取机器人ID失败({type(e).__name__}: {e}), "
                "已跳过该机器人; 网络受限时可在配置中手动填写 app_id"
            )
            return None
        data = result.get("data") if isinstance(result, dict) else None
        if result.get("code") != 1 or not isinstance(data, dict) or not data.get("botId"):
            logger.opt(colors=True).error(
                f"<r><bg #f8bbd0>获取机器人信息失败(token={_mask(token)}): "
                f"code={result.get('code')}, msg={escape_tag(str(result.get('msg')))}, "
                "请检查 token 是否正确</bg #f8bbd0></r>"
            )
            return None
        bot_id = str(data["botId"])
        logger.info(f"已通过 token 获取机器人ID: {bot_id}, webhook 上报地址: /yunhu/{bot_id}")
        return bot_id

    async def startup(self) -> None:
        for yhc in self._webhook_configs:
            try:
                info = await self._fetch_bot_profile(yhc)
            except Exception as e:
                # 网络异常时仍然以 app_id 注册, 保证上报事件可以被处理
                logger.warning(
                    f"获取 Bot {yhc.app_id} 信息失败({type(e).__name__}: {e}), "
                    "将以 app_id 作为昵称继续运行"
                )
                info = OpenBotInfoData(botId=yhc.app_id, nickname=yhc.app_id)
            if info is None:
                self.bot_apps.pop(yhc.app_id, None)
                continue
            if info.botId in self.bots:
                logger.error(f"Bot {info.botId} 已存在, 跳过重复的 webhook 配置")
                continue
            bot = Bot(self, info.botId, bot_config=yhc, nickname=info.nickname)
            self.bot_connect(bot)
            logger.info(f"Bot {info.nickname} ({info.botId}) connected [webhook]")

        for yhc in self._ws_configs:
            task = asyncio.create_task(self._ws_loop(yhc))
            task.add_done_callback(self.ws_tasks.discard)
            self.ws_tasks.add(task)

    async def shutdown(self) -> None:
        tasks = list(self.ws_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.ws_tasks.clear()

    def get_api_url(self, path: str) -> URL:
        return URL(API_BASE).joinpath("open-apis/v1/", path)

    async def get_bot_info(self, bot_config: YunHuConfig) -> BotInfo:
        """(非官方接口) 通过 app_id 获取机器人公开资料, 包含使用人数等信息"""
        response = await self.send_request(
            Request(
                "POST",
                "https://chat-web-go.jwzhd.com/v1/bot/bot-info",
                json={"botId": bot_config.app_id},
            ),
        )
        return type_validate_python(BotInfo, response)

    async def get_self_info(self, token: str) -> OpenBotInfo:
        """(官方接口) 获取 token 对应的机器人信息"""
        response = await self.send_request(
            Request("GET", self.get_api_url("bot/info"), params={"token": token}),
        )
        return type_validate_python(OpenBotInfo, response)

    async def _fetch_bot_profile(self, yhc: YunHuConfig) -> Optional[OpenBotInfoData]:
        """
        通过 token 获取机器人信息并校验配置。

        :return: 机器人信息; token 无效或配置不一致时返回 None
        :raise NetworkError: 网络错误
        """
        result = await self.get_self_info(yhc.token)
        if result.code != 1 or result.data is None:
            logger.opt(colors=True).error(
                f"<r><bg #f8bbd0>获取机器人信息失败(token={_mask(yhc.token)}): "
                f"code={result.code}, msg={escape_tag(result.msg)}, "
                "请检查 token 是否正确</bg #f8bbd0></r>"
            )
            return None
        info = result.data
        if yhc.app_id and yhc.app_id != info.botId:
            logger.error(
                f"配置的 app_id={yhc.app_id} 与 token 对应的机器人 {info.botId} 不一致, 已跳过"
            )
            return None
        yhc.app_id = info.botId
        if info.isStop:
            logger.warning(f"Bot {info.nickname} ({info.botId}) 当前处于停用状态")
        if info.isBanned:
            logger.warning(
                f"Bot {info.nickname} ({info.botId}) 当前处于封禁状态: "
                f"{info.banReason or '未知原因'}, 解封时间戳: {info.banEndTime or '永久'}"
            )
        return info

    async def _ws_loop(self, yhc: YunHuConfig) -> None:
        """WebSocket 订阅主循环, 断线自动重连"""
        interval = max(yhc.reconnect_interval, 0.5)
        delay = interval
        info: Optional[OpenBotInfoData] = None
        request = Request(
            "GET",
            URL(yhc.ws_url).update_query(token=yhc.token),
            # 服务端仅推送事件, 空闲时不会发送任何数据, 因此不能设置读超时
            timeout=Timeout(connect=10.0, read=None, close=10.0),
        )
        while True:
            bot: Optional[Bot] = None
            try:
                if info is None:
                    info = await self._fetch_bot_profile(yhc)
                    if info is None:
                        return
                if info.botId in self.bots:
                    logger.error(f"Bot {info.botId} 已存在, 跳过重复的 websocket 配置")
                    return

                async with self.websocket(request) as ws:
                    delay = interval
                    bot = Bot(self, info.botId, bot_config=yhc, nickname=info.nickname)
                    self.bot_connect(bot)
                    logger.info(
                        f"Bot {info.nickname} ({info.botId}) connected [websocket]"
                    )
                    await self._ws_receive_loop(bot, ws)

            except asyncio.CancelledError:
                raise
            except WebSocketClosed as e:
                logger.warning(f"Bot {yhc.app_id} WebSocket 连接已关闭: {e!r}")
            except Exception as e:
                if _is_unauthorized(e):
                    logger.opt(colors=True).error(
                        f"<r><bg #f8bbd0>WebSocket 鉴权失败(HTTP 401), token={_mask(yhc.token)} "
                        "无效, 停止重连</bg #f8bbd0></r>"
                    )
                    return
                logger.warning(
                    f"Bot {yhc.app_id or _mask(yhc.token)} WebSocket 连接异常: "
                    f"{type(e).__name__}: {e}"
                )
            finally:
                if bot is not None:
                    with suppress(Exception):
                        self.bot_disconnect(bot)
                    logger.info(f"Bot {bot.self_id} disconnected [websocket]")

            logger.info(f"{delay:.1f} 秒后尝试重新连接云湖 WebSocket")
            await asyncio.sleep(delay)
            delay = min(delay * 2, MAX_RECONNECT_INTERVAL)

    async def _ws_receive_loop(self, bot: Bot, ws: WebSocket) -> None:
        while True:
            raw = await ws.receive()
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                logger.debug(f"Received non-JSON websocket data: {raw!r}")
                continue
            logger.trace(f"Received websocket data: {data}")
            self._dispatch_event(bot, data)

    def _is_duplicate(self, bot: Bot, data: dict[str, Any]) -> bool:
        header = data.get("header")
        event_id = header.get("eventId") if isinstance(header, dict) else None
        if not event_id:
            return False
        key = (bot.self_id, str(event_id))
        if key in self._event_id_set:
            return True
        if len(self._event_id_queue) == self._event_id_queue.maxlen:
            self._event_id_set.discard(self._event_id_queue[0])
        self._event_id_queue.append(key)
        self._event_id_set.add(key)
        return False

    def _dispatch_event(self, bot: Bot, data: Any) -> None:
        if not isinstance(data, dict):
            return
        if self._is_duplicate(bot, data):
            logger.debug(f"Ignore duplicated event: {data.get('header')}")
            return
        if event := self.json_to_event(data):
            task = asyncio.create_task(bot.handle_event(event))
            task.add_done_callback(self.tasks.discard)
            self.tasks.add(task)

    async def send_request(self, request: Request, **data: Any):
        return_response = data.get("_return_response", False)
        use_stream = data.get("_use_stream", False)
        timeout: float = data.get("_timeout", self.config.api_timeout)
        request.timeout = timeout

        if not isinstance(self.driver, HTTPClientMixin):
            raise ApiNotAvailable

        try:
            if use_stream:
                result = []
                is_json = None
                async for response in self.driver.stream_request(request):
                    result.append(response.content)
                    if is_json is None:
                        is_json = (
                            response.headers.get("Content-Type", "").find(
                                "application/json"
                            )
                            != -1
                        )
                content = b"".join(result) if result else b""

                if not is_json:
                    return content
                content_str = content.decode("utf-8")
                return json.loads(content_str)

            response = await self.driver.request(request)

            if 200 <= response.status_code < 300:
                if not response.content:
                    raise ValueError("Empty response")

                if return_response:
                    return response

                if (
                    response.headers.get("Content-Type", "").find("application/json")
                    != -1
                ):
                    return json.loads(response.content)
                else:
                    return response.content

            raise NetworkError(
                f"HTTP request received unexpected "
                f"status code: {response.status_code}, "
                f"response content: {response.content}"
            )

        except YunHuAdapterException:
            raise

        except Exception as e:
            raise NetworkError(f"HTTP request failed: {type(e).__name__}: {e}") from e

    @override
    async def _call_api(  # pyright: ignore[reportIncompatibleMethodOverride]
        self, bot: Bot, api: str, **data: Any
    ) -> Any:
        logger.debug(f"Calling API: {api}")
        params = dict(data.get("params") or {})
        if api.startswith("https://"):
            url = api
        else:
            url = self.get_api_url(api)
            params["token"] = bot.bot_config.token
        request = Request(
            method=data["method"],
            url=url,
            files=data.get("files"),
            json=data.get("json"),
            data=data.get("data"),
            params=params,
        )

        result = await self.send_request(request, _use_stream=data.get("_use_stream"))
        if isinstance(result, dict) and result.get("code") != 1:
            raise ActionFailed(code=result.get("code"), message=result.get("msg"))
        return result

    async def _handle_http(self, request: Request) -> Response:
        bot_config = self.bot_apps.get(request.url.parts[-1])
        if bot_config is None:
            return Response(403, content="Corresponding bot config not found")

        data = None
        if request.content is not None:
            try:
                data = json.loads(request.content)
            except json.JSONDecodeError:
                return Response(400, content="Received non-JSON data")

        logger.debug(f"Received request: {data}")

        if data is not None:
            bot = self.bots.get(bot_config.app_id)
            if not isinstance(bot, Bot):
                return Response(404, content="Corresponding Bot instance not found")
            self._dispatch_event(bot, data)

        return Response(200)

    @classmethod
    def json_to_event(cls, json_data: Any) -> Optional[Event]:
        """将 json 数据转换为 Event 对象。

        参数:
            json_data: json 数据
        返回:
            Event 对象，如果解析失败则返回 None
        """
        if not isinstance(json_data, dict):
            return None

        try:
            header = json_data["header"]
            event_type = header.get("eventType", "")
            message = (json_data.get("event") or {}).get("message")
            if message:
                event_type += f".{message['chatType']}"
                if message.get("contentType") == "tip":
                    event_type = "group.tip"

            models = cls.get_event_model(event_type)
            errors: list[str] = []
            for model in models:
                try:
                    return type_validate_python(model, json_data)
                except Exception as e:
                    errors.append(f"{model.__name__}: {type(e).__name__}, {e}")

            if errors:
                logger.warning(
                    f"Unsupported event: {json_data}\nError: " + "\n".join(errors)
                )
                return None
            return type_validate_python(Event, json_data)

        except Exception as e:
            logger.error(
                f"Failed to parse event.\nRaw: {json_data}\nError: {type(e)}, {e}"
            )
            return None

    @classmethod
    def get_event_model(cls, event_name: str) -> list[type[Event]]:
        """根据事件名获取对应 `Event Model` 及 `FallBack Event Model` 列表，
        不包括基类 `Event`。
        """
        return [model.value for model in cls.event_models.prefixes(f".{event_name}")][
            ::-1
        ]
