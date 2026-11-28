from pathlib import Path
import re
import time
from typing import TYPE_CHECKING, Any, Callable, Literal, Optional, Union, cast
from typing_extensions import override

from nonebot.adapters import Bot as BaseBot
from nonebot.log import logger
from nonebot.compat import type_validate_python
from nonebot.message import handle_event


from .models import (
    Reply,
    SendMsgResponse,
    GroupInfo,
    UserInfo,
    BoardResponse,
    BaseTextContent,
    BASE_TEXT_TYPE,
    BaseNotice,
    ApiResponse,
    OpenBotInfo,
    BotGroupsResponse,
    GroupDetail,
    GroupMembersResponse,
    GroupTagListResponse,
)

from .exception import ActionFailed

from .config import YunHuConfig
from .event import (
    Event,
    GroupMessageEvent,
    InstructionMessageEvent,
    MessageEvent,
    PrivateMessageEvent,
    NoticeEvent,
)
from .message import Message, MessageSegment

if TYPE_CHECKING:
    from .adapter import Adapter


from .tool import fetch_bytes, guess_file_type


async def _check_reply(bot: "Bot", event: "Event"):
    if not isinstance(event, MessageEvent):
        return

    if not event.event.message.parentId:
        return

    if event.event.message.parentId != event.event.message.msgId:
        try:
            if event.event.message.chatType == "bot":
                chat_id = event.event.sender.senderId
            else:
                chat_id = event.event.message.chatId
            result = await bot.get_msg(
                event.event.message.parentId,
                chat_id,
                event.event.message.chatType,
            )
            if result.senderId == bot.bot_config.app_id:
                event.to_me = True
                event.reply = result

        except Exception as e:
            logger.error(f"Failed to get reply message e: {type(e)}, {e}")


def _check_at_me(bot: "Bot", event: "Event"):
    """
    :说明:

      检查消息是否提及Bot， 并去除@内容
    :参数:

      * ``bot: Bot``: Bot 对象
      * ``event: Event``: Event 对象
    """
    if not isinstance(event, MessageEvent):
        return

    at_list = event.event.message.content.at
    if not at_list:
        return

    if bot.bot_config.app_id in at_list:
        event.to_me = True

        message = event.get_message()

        i = 0
        while i < len(message):
            seg = message[i]
            # 如果是@消息段且是@当前机器人
            if seg.type == "at" and seg.data.get("user_id") == bot.bot_config.app_id:
                # 移除这个@消息段
                message.pop(i)
                # 如果前面有文本段，去除末尾空格
                if i > 0 and message[i - 1].type == "text":
                    message[i - 1].data["text"] = message[i - 1].data["text"].rstrip()
                # 如果后面还有文本段，去除开头空格
                if i < len(message) and message[i].type == "text":
                    message[i].data["text"] = message[i].data["text"].lstrip()
            else:
                i += 1


def _check_nickname(bot: "Bot", event: "Event"):
    """
    :说明:

      检查消息开头是否存在昵称，去除并赋值 ``event.to_me``

    :参数:

      * ``bot: Bot``: Bot 对象
      * ``event: Event``: Event 对象
    """
    if not isinstance(event, MessageEvent):
        return
    first_msg_seg: MessageSegment = event.get_message()[0]
    if first_msg_seg.type != "text":
        return

    if nicknames := set(filter(lambda n: n, bot.config.nickname)):
        # check if the user is calling me with my nickname
        nickname_regex = "|".join(nicknames)
        first_text = first_msg_seg.data["text"]

        if m := re.search(
            rf"^({nickname_regex})([\s,，]*|$)", first_text, re.IGNORECASE
        ):
            nickname = m[1]
            logger.debug(f"User is calling me {nickname}")
            event.to_me = True
            first_msg_seg.data["text"] = first_text[m.end() :]


async def send(
    bot: "Bot",
    event: Event,
    message: Union[str, Message, MessageSegment],
    at_sender: bool = False,
    reply_to: Union[bool, None, str, int] = False,
) -> SendMsgResponse:  # sourcery skip: use-fstring-for-concatenation
    """默认回复消息处理函数。"""

    message = message if isinstance(message, Message) else Message(message)

    if isinstance(event, GroupMessageEvent):
        receive_id, receive_type = event.event.message.chatId, "group"
    elif isinstance(event, PrivateMessageEvent):
        receive_id, receive_type = event.get_user_id(), "user"
    elif isinstance(event, InstructionMessageEvent):
        receive_type = event.event.message.chatType
        if receive_type == "bot":
            receive_id = event.get_user_id()
            receive_type = "user"
        else:
            receive_id = event.event.message.chatId
    elif isinstance(event, NoticeEvent):
        notice = cast(BaseNotice, event.event)
        receive_type = notice.chatType
        if receive_type == "user":
            # 私聊场景下 chatId 可能是机器人ID, 回复对象应为触发事件的用户
            receive_id = notice.userId or notice.chatId
        else:
            receive_id = notice.chatId
    else:
        raise ValueError("Cannot guess `receive_id` and `receive_type` to reply!")

    full_message = Message()  # create a new message for prepending
    try:
        sender_id = event.get_user_id()
    except ValueError:
        sender_id = ""
    at_sender = at_sender and bool(sender_id)
    if at_sender:
        if hasattr(event.event, "sender"):
            nickname = event.event.sender.senderNickname
        else:
            nickname = await bot._get_user_nickname(event.get_user_id())
        full_message += MessageSegment.at(user_id=event.get_user_id(), name=nickname)
    full_message += message
    # 在序列化消息前完成资源上传
    full_message = await upload_resource_data(bot, full_message)
    content, msg_type = full_message.serialize()
    if reply_to is True and isinstance(event, MessageEvent):
        parent_id = event.event.message.msgId
    elif isinstance(reply_to, (str, int)):
        parent_id = str(reply_to)
    else:
        parent_id = None

    return await bot.send_msg(receive_type, receive_id, content, msg_type, parent_id)


async def upload_resource_data(
    bot: "Bot",
    message: Message,
) -> Message:
    """
    遍历消息段，查找image、video、file类型并上传raw/url数据

    :params message: 要处理的消息对象

    :returns: 处理后的消息对象，其中缺失key的资源段已被设置key
    """
    resource_config: dict[str, tuple[str, Callable, Callable]] = {
        "image": ("imageKey", bot.upload_image, MessageSegment.image),
        "video": ("videoKey", bot.upload_video, MessageSegment.video),
        "file": ("fileKey", bot.upload_file, MessageSegment.file),
    }

    processed_message = Message()

    for segment in message:
        if segment.type not in resource_config:
            processed_message.append(segment)
            continue

        key_field, upload_method, segment_builder = resource_config[segment.type]

        # 已有key，直接添加
        if segment.data[key_field]:
            processed_message += segment
            continue

        raw = segment.data["raw"]
        url = segment.data["url"]

        # 上传资源
        if raw or url:
            resource_url, key = await upload_method(raw or url)
            processed_message += segment_builder(
                url=resource_url,
                **{key_field: key},
            )
        else:
            # 既无raw也无url，保持原样
            processed_message += segment

    return processed_message


class Bot(BaseBot):
    send_handler: Callable[["Bot", Event, Union[str, Message, MessageSegment]], Any] = (
        send
    )
    bot_config: YunHuConfig
    """Bot 配置"""
    nickname: str
    """Bot 昵称"""
    _user_nickname_cache: dict[str, tuple[float, str]]
    """user_id -> (expire_ts, nickname)"""
    _USER_NICK_TTL: int = 300  # 5 分钟
    """单个昵称缓存有效期，秒"""

    @override
    def __init__(
        self,
        adapter: "Adapter",
        self_id: str,
        *,
        bot_config: YunHuConfig,
        nickname: str,
    ):
        super().__init__(adapter, self_id)
        self.bot_config = bot_config
        self.nickname = nickname
        self._user_nickname_cache = {}

    async def _get_user_nickname(self, user_id: str) -> str:
        """带 TTL 的用户昵称缓存封装"""
        now = time.time()
        cached = self._user_nickname_cache.get(user_id)
        if cached and cached[0] > now:
            return cached[1]

        user_info = await self.get_user_info(user_id)
        if user_info.data and user_info.data.user.nickname:
            nickname = user_info.data.user.nickname
        else:
            nickname = user_id

        self._user_nickname_cache[user_id] = (now + self._USER_NICK_TTL, nickname)
        return nickname

    async def get_msgs(
        self, chat_id: str, chat_type: Literal["user", "group"], **params: Any
    ) -> list[Reply]:
        """
        获取消息列表

        :params chat_id: 获取消息对象ID
                用户: 使用userId
                群: 使用groupId
        :param chat_type: 获取消息对象类型
            用户: user
            群: group
        :params str message_id: 起始消息ID，不填时可以配合before参数返回最近的N条消息
        :params int before: 指定消息ID前N条，默认0条
        :params int after: 指定消息ID后N条，默认0条
        """
        response = await self.call_api(
            "bot/messages",
            method="GET",
            params={
                "chat-id": chat_id,
                "chat-type": chat_type,
                **params,
            },
        )
        if "data" not in response:
            raise ActionFailed(
                message=response.get("msg", "Unknown error"),
            )
        return type_validate_python(list[Reply], response["data"]["list"])

    async def get_msg(
        self, message_id: str, chat_id: str, chat_type: Literal["group", "user", "bot"]
    ) -> Reply:
        """
        获取指定消息

        :params str message_id: 消息ID
        :params str chat_id: 获取消息对象ID
                用户: 使用userId
                群: 使用groupId
        :param chat_type: 获取消息对象类型
            用户: user
            机器人: bot(自动转为user)
            群: group
        """
        if chat_type == "bot":
            chat_type = "user"
        response = await self.call_api(
            "bot/messages",
            method="GET",
            params={
                "message-id": message_id,
                "chat-id": chat_id,
                "chat-type": chat_type,
                "before": 1,
            },
        )
        if "data" not in response:
            raise ActionFailed(
                message=response.get("msg", "Unknown error"),
            )
        messages = response["data"].get("list") or []
        for item in messages:
            if item.get("msgId") == message_id:
                return type_validate_python(Reply, item)
        if not messages:
            raise ActionFailed(message=f"Message {message_id} not found")
        return type_validate_python(Reply, messages[0])

    async def delete_msg(
        self, message_id: str, chat_id: str, chat_type: Literal["user", "group"]
    ):
        """
        撤回指定消息

        :params str message_id: 撤回消息ID
        :params str chat_id: 撤回消息对象ID
                用户: 使用userId
                群: 使用groupId
        :param chat_type: 撤回消息对象类型
            用户: user
            群: group
        """
        return await self.call_api(
            "bot/recall",
            method="POST",
            json={
                "msgId": message_id,
                "chatId": chat_id,
                "chatType": chat_type,
            },
        )

    async def edit_msg(
        self,
        message_id: str,
        recvId: str,
        recvType: Literal["user", "group"],
        content: Union[BaseTextContent, dict[str, Any]],
        content_type: Union[BASE_TEXT_TYPE, Literal["image", "file"]],
    ):
        """
        编辑消息

        :params str message_id: 消息ID
        :params str recvId: 接收对象ID
                用户: 使用userId
                群: 使用groupId
        :param recvType: 接收对象类型
            用户: user
            群: group
        :params content: 消息内容
        :param content_type: 消息类型
        """
        return await self.call_api(
            "bot/edit",
            method="POST",
            json={
                "msgId": message_id,
                "recvId": recvId,
                "recvType": recvType,
                "contentType": content_type,
                "content": content,
            },
        )

    async def get_group_info(self, group_id: str):
        """获取群信息"""

        response = await self.call_api(
            "https://chat-web-go.jwzhd.com/v1/group/group-info",
            method="POST",
            json={"groupId": group_id},
        )
        return type_validate_python(GroupInfo, response)

    async def get_user_info(self, user_id: str):
        """获取用户信息"""

        response = await self.call_api(
            "https://chat-web-go.jwzhd.com/v1/user/homepage",
            method="GET",
            params={"userId": user_id},
        )
        return type_validate_python(UserInfo, response)

    async def set_group_board(
        self,
        content: str,
        content_type: BASE_TEXT_TYPE,
        group_id: str,
        memberId: Optional[str] = None,
        expire_time: int = 0,
    ):
        """
        设置群看板

        :param content: 看板内容
        :param content_type: 看板内容类型
        :param group_id: 群ID
        :param memberId: 成员ID(可为指定成员设置，留空则全局设置)
        :param expire_time: 看板过期时间戳(0为不过期)
        """
        response = await self.call_api(
            "bot/board",
            method="POST",
            json={
                "chatType": "group",
                "content": content,
                "contentType": content_type,
                "chatId": group_id,
                "memberId": memberId,
                "expireTime": expire_time,
            },
        )
        return type_validate_python(BoardResponse, response)

    async def dismiss_group_board(
        self,
        group_id: str,
        memberId: Optional[str] = None,
    ):
        """
        移除群看板

        :param group_id: 群ID
        :param memberId: 成员ID(可为指定成员取消，留空则全部取消)
        """
        response = await self.call_api(
            "bot/board-dismiss",
            method="POST",
            json={
                "chatType": "group",
                "chatId": group_id,
                "memberId": memberId,
            },
        )
        return type_validate_python(BoardResponse, response)

    async def set_user_board(
        self,
        content: str,
        content_type: BASE_TEXT_TYPE,
        user_id: str,
        expire_time: int = 0,
    ):
        """
        设置用户看板

        :param content: 看板内容
        :param content_type: 看板内容类型
        :param user_id: 用户ID
        :param expire_time: 看板过期时间戳(0为不过期)
        """
        response = await self.call_api(
            "bot/board",
            method="POST",
            json={
                "chatType": "user",
                "content": content,
                "contentType": content_type,
                "chatId": user_id,
                "expireTime": expire_time,
            },
        )
        return type_validate_python(BoardResponse, response)

    async def dismiss_user_board(
        self,
        user_id: str,
    ):
        """
        移除用户看板

        :param user_id: 用户ID
        """
        response = await self.call_api(
            "bot/board-dismiss",
            method="POST",
            json={
                "chatType": "user",
                "chatId": user_id,
            },
        )
        return type_validate_python(BoardResponse, response)

    async def set_all_board(
        self,
        content: str,
        content_type: BASE_TEXT_TYPE,
        expire_time: int = 0,
    ):
        """
        设置全局看板

        :param content: 看板内容
        :param content_type: 看板内容类型
        :param expire_time: 看板过期时间戳(0为不过期)
        """
        response = await self.call_api(
            "bot/board-all",
            method="POST",
            json={
                "content": content,
                "contentType": content_type,
                "expireTime": expire_time,
            },
        )
        return type_validate_python(BoardResponse, response)

    async def dismiss_all_board(self):
        """
        移除全局看板
        """
        response = await self.call_api(
            "bot/board-all-dismiss",
            method="POST",
        )
        return type_validate_python(BoardResponse, response)

    async def get_self_info(self) -> OpenBotInfo:
        """(官方接口) 获取当前机器人信息, 包括停用与封禁状态"""
        response = await self.call_api("bot/info", method="GET")
        return type_validate_python(OpenBotInfo, response)

    async def get_bot_groups(self, page: int = 1, size: int = 20) -> BotGroupsResponse:
        """
        (官方接口) 分页获取机器人所在群列表

        :param page: 页码, 1-1000000
        :param size: 每页条数, 1-100
        """
        response = await self.call_api(
            "bot/groups", method="GET", params={"page": page, "size": size}
        )
        return type_validate_python(BotGroupsResponse, response)

    async def get_group_detail(self, group_id: str) -> GroupDetail:
        """
        (官方接口) 获取群信息, 包括封禁状态和机器人在群内的管理权限

        与 `get_group_info` 不同, 该接口要求机器人在群内
        """
        response = await self.call_api(
            "group/info", method="GET", params={"groupId": group_id}
        )
        return type_validate_python(GroupDetail, response)

    async def get_group_members(
        self, group_id: str, page: int = 1, size: int = 20
    ) -> GroupMembersResponse:
        """
        (官方接口) 分页获取群成员列表

        需要群主或管理员开启 “允许获取群成员列表” 权限
        """
        response = await self.call_api(
            "group/members",
            method="GET",
            params={"groupId": group_id, "page": page, "size": size},
        )
        return type_validate_python(GroupMembersResponse, response)

    async def batch_send_msg(
        self,
        receive_type: Literal["group", "user"],
        receive_ids: list[str],
        content: dict[str, Any],
        content_type: str,
    ) -> ApiResponse:
        """
        批量发送消息

        :param receive_type: 接收对象类型 user/group
        :param receive_ids: 接收对象ID列表
        :param content: 消息内容, 可由 `Message.serialize()` 生成
        :param content_type: 消息类型 text/image/file/markdown/html
        """
        response = await self.call_api(
            "bot/batch_send",
            method="POST",
            json={
                "recvIds": receive_ids,
                "recvType": receive_type,
                "contentType": content_type,
                "content": content,
            },
        )
        return type_validate_python(ApiResponse, response)

    async def gag_member(self, group_id: str, user_id: str, duration: int) -> ApiResponse:
        """
        群内禁言/解除禁言, 需要 `允许禁言用户` 权限

        :param duration: 禁言时长(秒), 0 解除禁言, -1 永久禁言;
            官方可选值 600/3600/21600/43200
        """
        response = await self.call_api(
            "group/gag-member",
            method="POST",
            json={"userId": user_id, "groupId": group_id, "gag": duration},
        )
        return type_validate_python(ApiResponse, response)

    async def remove_group_member(self, group_id: str, user_id: str) -> ApiResponse:
        """移除群成员, 需要 `允许移除群成员` 权限"""
        response = await self.call_api(
            "group/remove-member",
            method="POST",
            json={"userId": user_id, "groupId": group_id},
        )
        return type_validate_python(ApiResponse, response)

    async def set_group_msg_type_limit(
        self, group_id: str, types: Union[str, list[str], None] = None
    ) -> ApiResponse:
        """
        控制群内允许发送的消息类型, 需要 `允许修改群信息` 权限

        :param types: 允许的类型, 如 ["text", "image"] 或 "text,image";
            为空表示不限制。可选: text/image/markdown/file/post/expression/html/video/audio/liveAudio
        """
        if isinstance(types, list):
            types = ",".join(types)
        response = await self.call_api(
            "group/msg-type-limit",
            method="POST",
            json={"groupId": group_id, "type": types or ""},
        )
        return type_validate_python(ApiResponse, response)

    async def get_group_tags(self, group_id: str) -> GroupTagListResponse:
        """获取群标签列表"""
        response = await self.call_api(
            "group/tag/list", method="POST", json={"groupId": group_id}
        )
        return type_validate_python(GroupTagListResponse, response)

    async def create_group_tag(
        self,
        group_id: str,
        tag: str,
        color: Optional[str] = None,
        desc: Optional[str] = None,
        sort: Optional[int] = None,
    ) -> ApiResponse:
        """
        创建群标签

        :param tag: 标签名称, 最长9个字符
        :param color: 标签颜色, 格式 #RRGGBB
        """
        body: dict[str, Any] = {"groupId": group_id, "tag": tag}
        body.update(
            {k: v for k, v in {"color": color, "desc": desc, "sort": sort}.items() if v is not None}
        )
        response = await self.call_api("group/tag/create", method="POST", json=body)
        return type_validate_python(ApiResponse, response)

    async def edit_group_tag(
        self,
        group_id: str,
        tag: str,
        new_tag: Optional[str] = None,
        color: Optional[str] = None,
        desc: Optional[str] = None,
        sort: Optional[int] = None,
    ) -> ApiResponse:
        """修改群标签"""
        body: dict[str, Any] = {"groupId": group_id, "tag": tag}
        body.update(
            {
                k: v
                for k, v in {
                    "newTag": new_tag,
                    "color": color,
                    "desc": desc,
                    "sort": sort,
                }.items()
                if v is not None
            }
        )
        response = await self.call_api("group/tag/edit", method="POST", json=body)
        return type_validate_python(ApiResponse, response)

    async def delete_group_tag(self, group_id: str, tag: str) -> ApiResponse:
        """删除群标签"""
        response = await self.call_api(
            "group/tag/delete", method="POST", json={"groupId": group_id, "tag": tag}
        )
        return type_validate_python(ApiResponse, response)

    async def add_user_tag(self, group_id: str, user_id: str, tag: str) -> ApiResponse:
        """给群成员添加标签"""
        response = await self.call_api(
            "group/tag/user-relate",
            method="POST",
            json={"groupId": group_id, "userId": user_id, "tag": tag},
        )
        return type_validate_python(ApiResponse, response)

    async def remove_user_tag(self, group_id: str, user_id: str, tag: str) -> ApiResponse:
        """移除群成员的标签"""
        response = await self.call_api(
            "group/tag/user-relate-cancel",
            method="POST",
            json={"groupId": group_id, "userId": user_id, "tag": tag},
        )
        return type_validate_python(ApiResponse, response)

    async def send_msg(
        self,
        receive_type: Literal["group", "user"],
        receive_id: str,
        content: dict[str, Any],
        content_type: str,
        parent_id: Optional[str] = None,
    ):
        """
        发送消息

        :param receive_type: 接收对象类型
                用户: user
                群: group
        :param receive_id: 接收对象ID
                用户: 使用userId
                群: 使用groupId
        :param content_type: 消息类型,取值如下text/image/video/file/markdown/html
        :param parent_id: 被引用的消息ID
        """
        if self.bot_config.use_stream and content_type in {"text", "markdown"}:
            result = await self.call_api(
                "bot/send-stream",
                method="POST",
                params={
                    "recvId": receive_id,
                    "recvType": receive_type,
                    "contentType": content_type,
                },
                data=content["text"].encode("utf-8"),
                _use_stream=True,
            )
        else:
            result = await self.call_api(
                "bot/send",
                method="POST",
                json={
                    "recvId": receive_id,
                    "recvType": receive_type,
                    "content": content,
                    "contentType": content_type,
                    "parentId": parent_id,
                },
            )
        return type_validate_python(SendMsgResponse, result)

    async def upload_file(
        self,
        src: Union[str, bytes, Path],
    ):
        """
        上传文件

        :param src: 文件资源地址,支持 url, bytes, Path
        :return: (文件链接,文件key)
        """
        if isinstance(src, str):
            src = await fetch_bytes(self.adapter, src)
        if isinstance(src, Path):
            src = src.read_bytes()

        extension = guess_file_type(src)[0] or "dat"

        files = [("file", (f"file.{extension}", src))]

        response = await self.call_api("file/upload", method="POST", files=files)
        if "data" not in response:
            raise ActionFailed(
                message=response.get("msg", "Unknown error"),
            )
        fileKey = response["data"]["fileKey"]
        return (
            f"https://chat-file.jwznb.com/{fileKey}.{extension}",
            fileKey,
        )

    async def upload_video(
        self,
        src: Union[str, bytes, Path],
    ) -> tuple[str, str]:
        """
        上传视频

        :param src: 视频资源地址,支持 url, bytes, Path
        :return: (视频链接,视频key)
        """
        if isinstance(src, str):
            src = await fetch_bytes(self.adapter, src)
        if isinstance(src, Path):
            src = src.read_bytes()

        extension = guess_file_type(src, "video/")[0] or "mp4"

        videos = [("video", (f"video.{extension}", src))]

        response = await self.call_api("video/upload", method="POST", files=videos)
        if "data" not in response:
            raise ActionFailed(
                message=response.get("msg", "Unknown error"),
            )
        videoKey = response["data"]["videoKey"]
        return (
            f"https://chat-video1.jwznb.com/{videoKey}.{extension}",
            videoKey,
        )

    async def upload_image(self, src: Union[str, bytes, Path]) -> tuple[str, str]:
        """
        上传图片

        :param src: 图片资源地址,支持 url, bytes, Path
        :return: (图片链接,图片key)
        """
        if isinstance(src, str):
            src = await fetch_bytes(self.adapter, src)
        if isinstance(src, Path):
            src = src.read_bytes()

        extension, mime = guess_file_type(src, "image/")

        validMime = {
            "image/jpeg",
            "image/png",
            "image/gif",
            "image/webp",
            "image/bmp",
            "image/tiff",
            "image/svg+xml",
            "image/x-icon",
        }

        if not extension or mime not in validMime:
            raise ValueError(f"Invalid image type: {mime}")

        images = [("image", (f"image.{extension}", src))]

        response = await self.call_api("image/upload", method="POST", files=images)
        if "data" not in response:
            raise ActionFailed(
                message=response.get("msg", "Unknown error"),
            )
        imageKey = response["data"]["imageKey"]
        return (
            f"https://chat-img.jwznb.com/{imageKey}.{extension}",
            imageKey,
        )

    @override
    async def send(  # pyright: ignore[reportIncompatibleMethodOverride]
        self,
        event: Event,
        message: Union[str, Message, MessageSegment],
        **kwargs: Any,
    ) -> SendMsgResponse:
        """
        根据 `event` 向触发事件的主体回复消息。

        :params event: Event 对象
        :params message: 要发送的消息
        :params at_sender: 是否 @ 事件主体, 默认为 False
        :params reply_to: 是否回复事件主体, 默认为 False,若传入message_id, 则回复message_id指向的消息
        返回:
            API 调用返回数据
        异常:
            ValueError: 缺少 `user_id`, `group_id`
            NetworkError: 网络错误
            ActionFailed: API 调用失败
        """
        return await self.__class__.send_handler(self, event, message, **kwargs)

    @override
    async def call_api(self, api: str, **data) -> Any:
        """
        :说明:
          调用 云湖 协议 API
        :参数:
          * ``api: str``: API 名称
          * ``**data: Any``: API 参数
        :返回:
          - ``Any``: API 调用返回数据
        :异常:
          - ``NetworkError``: 网络错误
          - ``ActionFailed``: API 调用失败
        """
        return await super().call_api(api, **data)

    async def handle_event(self, event: Event) -> None:
        if isinstance(event, MessageEvent):
            _check_at_me(self, event)
            _check_nickname(self, event)
            await _check_reply(self, event)
        await handle_event(self, event)
