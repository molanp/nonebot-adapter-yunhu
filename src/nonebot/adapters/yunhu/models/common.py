from enum import IntEnum
import json
from typing import Literal, Optional, Union, Any
from typing_extensions import NotRequired, TypedDict
from pydantic import BaseModel, Field
from nonebot.compat import (
    model_validator,
    model_dump,
    field_validator,
    PYDANTIC_V2,
    ConfigDict,
)


class PostContentTypeEnum(IntEnum):
    TEXT = 1
    """普通文章"""
    MARKDOWN = 2
    """MarkDown文章"""


class EventHeader(BaseModel):
    eventId: str
    """事件ID，全局唯一"""
    eventTime: int
    """事件产生的时间，毫秒13位时间戳"""
    eventType: str
    """事件类型"""


class Sender(BaseModel):
    """发送者信息"""

    senderId: str
    """发送者ID，给用户回复消息需要该字段"""
    senderType: Literal["user"]
    """发送者用户类型"""
    senderUserLevel: Literal["owner", "administrator", "member", "unknown"]
    """发送者级别(群主[私聊消息也为owner]、管理员、群成员、未知[tip消息等])"""
    senderNickname: str
    """发送者昵称"""
    senderAvatarUrl: str
    """发送者头像Url"""


class Chat(BaseModel):
    """
    聊天信息

    需在群聊中的 `chatType` 为 `group` , `chatId` 为群ID;

    在私聊中的 `chatType` 为 `bot`, `chatId` 为机器人ID

    """

    chatId: str
    """聊天ID"""
    chatType: Literal["bot", "group"]
    """聊天类型"""


class CommonContent(BaseModel):
    """通用消息内容"""

    at: Optional[list[str]] = Field(None)
    """被@的成员id列表"""

    def to_dict(self) -> dict[str, Any]:
        """通用模型解构"""
        dict_ = model_dump(self)
        dict_.pop("contentType", None)
        return dict_


class TextContent(CommonContent):
    contentType: Literal["text"] = Field("text")
    text: str


class ImageContent(CommonContent):
    contentType: Literal["image"] = Field("image")
    url: str = Field(alias="imageUrl")
    """图片地址(直接访问需要Refer:https://www.yhchat.com/)"""
    name: str = Field(alias="imageName")
    """图片文件名"""
    width: int = Field(alias="imageWidth")
    """图片宽度 (像素)"""
    height: int = Field(alias="imageHeight")
    """图片高度 (像素)"""
    imageKey: str
    """图片hash"""

    if PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)  # type: ignore
    else:

        class Config:
            allow_population_by_field_name = True

    @model_validator(mode="before")
    @classmethod
    def _fill_image_key(cls, values: dict[str, Any]) -> dict[str, Any]:
        if "expressionId" in values:
            # 表情包的处理方法
            values["imageUrl"] = f"https://chat-image1.jwznb.com/{values['imageName']}"
            values["imageName"] = values["imageName"].split("/")[-1]
        values["imageKey"] = values["imageName"].split(".")[0]
        return values


class VideoContent(CommonContent):
    contentType: Literal["video"] = Field("video")
    url: str = Field(alias="videoUrl")
    """视频地址(直接访问需要Refer:https://myapp.jwznb.com)"""
    duration: int = Field(alias="videoDuration")
    """视频时长 (秒)"""
    videoKey: str
    """视频key"""

    if PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)  # type: ignore
    else:

        class Config:
            allow_population_by_field_name = True

    @model_validator(mode="before")
    @classmethod
    def _fill_video_url(cls, values: dict[str, Any]) -> dict[str, Any]:
        values["videoKey"] = values["videoUrl"].split(".")[0]
        values["videoUrl"] = f"https://chat-video1.jwznb.com/{values['videoUrl']}"
        return values


class HTMLContent(CommonContent):
    contentType: Literal["html"] = Field("html")
    text: str


class MarkdownContent(CommonContent):
    contentType: Literal["markdown"] = Field("markdown")
    text: str


class PostContent(CommonContent):
    contentType: Literal["post"] = Field("post")
    text: str
    """文章预览文本"""
    postId: int
    """文章ID"""
    postTitle: str
    """文章标题"""
    postContent: str
    """文章内容"""
    postContentType: PostContentTypeEnum
    """文章的文本类别"""


class FileContent(CommonContent):
    contentType: Literal["file"] = Field("file")
    name: str = Field(alias="fileName")
    """文件名"""
    url: str = Field(alias="fileUrl")
    """文件地址"""
    size: int = Field(alias="fileSize")
    """文件大小 (字节)"""
    fileKey: str
    """文件key"""

    if PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)  # type: ignore
    else:

        class Config:
            allow_population_by_field_name = True

    @model_validator(mode="before")
    @classmethod
    def _fill_video_url(cls, values: dict[str, Any]) -> dict[str, Any]:
        values["fileKey"] = values["fileUrl"]
        values["fileUrl"] = f"https://chat-file.jwznb.com/{values['fileUrl']}"
        return values


class FormDetail(BaseModel):
    id: str
    """表单ID"""
    type: Literal["input", "textarea", "radio", "checkbox", "switch", "select"]
    """表单类型"""
    label: str
    """表单标签"""
    value: Optional[str] = None
    """输入框/开关值"""
    selectIndex: Optional[int] = None
    """单选框/选择框选中索引"""
    selectValue: Optional[str] = None
    """单选框选中选项"""
    selectStatus: Optional[list[bool]] = None
    """多选框选中状态"""
    selectValues: Optional[list[str]] = None
    """多选框选中选项"""


class FormContent(CommonContent):
    contentType: Literal["form"] = Field("form")
    formJson: dict[str, FormDetail]
    """表单数据"""


class AudioContent(CommonContent):
    """音频数据，只收不发"""

    contentType: Literal["audio"] = Field("audio")
    url: str = Field(alias="audioUrl")
    """音频地址(直接访问需要Refer:https://myapp.jwznb.com)"""
    duration: int = Field(alias="audioDuration")
    """音频时长,单位秒"""

    if PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)  # type: ignore
    else:

        class Config:
            allow_population_by_field_name = True

    @model_validator(mode="before")
    @classmethod
    def _fill_video_url(cls, values: dict[str, Any]) -> dict[str, Any]:
        values["audioUrl"] = f"https://chat-audio1.jwznb.com/{values['audioUrl']}"
        return values


Content = Union[
    TextContent,
    HTMLContent,
    ImageContent,
    MarkdownContent,
    FileContent,
    VideoContent,
    FormContent,
    AudioContent,
    PostContent,
]


KNOWN_CONTENT_TYPES = {"text", "html", "image", "markdown", "file", "video", "form", "audio", "post"}
"""适配器可解析的消息类型"""


def _normalize_content(values: dict[str, Any]) -> dict[str, Any]:
    """统一 content 的 contentType, 并为未支持的消息类型提供文本兜底"""
    content = values.get("content")
    if not isinstance(content, dict) or not content:
        return values
    ct = content.get("contentType") or values.get("contentType")
    if ct == "expression":
        ct = "image"
    if ct and ct not in KNOWN_CONTENT_TYPES:
        values["rawContent"] = content
        values["contentType"] = "text"
        text = content.get("text") or f"[{ct}]"
        values["content"] = {"contentType": "text", "text": text}
        return values
    if ct:
        values["content"] = {**content, "contentType": ct}
        values["contentType"] = ct
    return values


class EventMessage(BaseModel):
    msgId: str
    """消息ID,全局唯一"""
    parentId: Optional[str] = None
    """引用消息时的父消息ID"""
    sendTime: int
    """消息发送时间，毫秒13位时间戳"""
    chatId: str
    """
    当前聊天的对象ID

    单聊消息,`chatId`即对方用户ID

    群聊消息,`chatId`即群ID

    机器人消息,`chatId`即机器人ID
    """
    chatType: Literal["group", "bot"]
    """当前聊天的对象类型(group: 群聊, bot: 单聊)"""
    contentType: str
    """消息内容类型（可能不存在于 incoming content）"""
    # 使用 discriminator 让 pydantic 根据 content.contentType 选择子模型
    content: Content = Field(..., discriminator="contentType")
    """消息正文（根据 contentType 解析为不同模型）"""
    commandId: Optional[int] = None
    """指令ID, 可用来区分用户发送的指令"""
    commandName: Optional[str] = None
    """指令名称, 可用来区分用户发送的指令"""

    rawContent: Optional[dict[str, Any]] = None
    """未支持的消息类型的原始内容"""

    @model_validator(mode="before")
    @classmethod
    def _fill_content_type(cls, values: dict[str, Any]) -> dict[str, Any]:
        """确保 content 内包含 contentType（discriminator 需要）"""
        return _normalize_content(dict(values))


class MessageEventDetail(BaseModel):
    sender: Sender
    chat: Chat
    message: EventMessage


class Reply(BaseModel):
    msgId: str
    """消息ID"""
    parentId: str = ""
    """引用消息时的父消息ID"""
    senderId: str
    """发送者ID"""
    senderType: Literal["bot", "user"]
    """发送者类型"""
    senderNickname: str
    """发送者昵称"""
    contentType: str
    """消息内容类型"""
    content: Content = Field(..., discriminator="contentType")
    """消息正文（根据 contentType 解析为不同模型）"""
    commandId: Optional[int] = None
    """指令ID, 可用来区分用户发送的指令"""
    commandName: Optional[str] = None
    """指令名称, 可用来区分用户发送的指令"""
    sendTime: int
    """消息发送时间，毫秒13位时间戳"""

    rawContent: Optional[dict[str, Any]] = None
    """未支持的消息类型的原始内容"""

    @model_validator(mode="before")
    @classmethod
    def _fill_content_type(cls, values: dict[str, Any]) -> dict[str, Any]:
        """确保 content 内包含 contentType（discriminator 需要）"""
        values = dict(values)
        if not values.get("content"):
            values["content"] = {"contentType": "text", "text": "空消息"}
            values["contentType"] = "text"
            return values
        return _normalize_content(values)


class BaseNotice(BaseModel):
    """基础通知数据结构"""

    time: int
    """触发事件时间戳,毫秒13位时间戳"""
    chatId: str = Field(alias="recvId")
    """触发事件的对象ID(群环境为群号，单聊环境为机器人ID或用户ID,建议使用 `userId` 来获取用户id)"""
    chatType: Literal["group", "user"] = Field(alias="recvType")
    """触发事件对象类型(单聊统一为 `user`)"""
    userId: str = ""
    """触发事件用户ID"""

    if PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)  # type: ignore
    else:

        class Config:
            allow_population_by_field_name = True

    @field_validator("chatType", mode="before")
    @classmethod
    def validate_chat_type(cls, value: str) -> str:
        """验证并转换chatType字段(私聊场景的 bot / private 统一转为 user)"""
        if value in {"bot", "private"}:
            value = "user"
        return value


class GroupNoticeDetail(BaseNotice):
    """群组通知数据结构"""

    nickname: str
    """触发事件用户昵称"""
    avatarUrl: str
    """触发事件用户头像URL"""


class BotNoticeDetail(BaseNotice):
    """机器人通知数据结构"""

    nickname: str
    """触发事件用户昵称"""
    avatarUrl: str
    """触发事件用户头像URL"""


ButtonActionType = Literal[1, 2, 3]
"""按钮动作类型
- 1 = 跳转URL
- 2 = 复制
- 3 = 汇报 value 内容
"""


class ButtonBody(TypedDict):
    """按钮消息体"""

    text: str
    """按钮上的文字"""
    actionType: ButtonActionType
    """按钮动作类型：1=跳转URL，2=复制，3=汇报"""
    url: NotRequired[str]
    """跳转URL,当actionType为1时使用"""
    value: NotRequired[str]
    """当actionType为2时，该值会复制到剪贴板"""


class ButtonReportNoticeDetail(BaseNotice):
    """按钮汇报事件"""

    msgId: str
    """被触发按钮的消息ID"""
    value: str
    """被点击的按钮的value值"""


class ShortcutMenuNoticeDetail(BaseNotice):
    """快捷菜单事件"""

    botId: str
    """机器人ID"""
    menuId: str
    """菜单ID"""
    menuType: int
    """菜单类型"""
    menuAction: int
    """菜单动作类型"""
    senderType: str = "user"
    """发送者类型"""

    @model_validator(mode="before")
    @classmethod
    def _fill_fields(cls, values: dict[str, Any]) -> dict[str, Any]:
        values = dict(values)
        values.setdefault("time", values.get("sendTime", 0))
        values.setdefault("userId", values.get("senderId", ""))
        return values


class BotSettingNoticeDetail(BaseNotice):
    """机器人设置事件(群内机器人设置被修改)"""

    groupId: str
    """群ID"""
    groupName: str = ""
    """群名称"""
    avatarUrl: str = ""
    """群头像URL"""
    settingJson: str = ""
    """机器人设置的JSON字符串"""

    @property
    def settings(self) -> dict[str, Any]:
        """解析后的机器人设置"""
        try:
            data = json.loads(self.settingJson or "{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}


class A2UIButtonReportNoticeDetail(BaseNotice):
    """A2UI 表单/按钮事件"""

    msgId: str
    """消息ID"""
    actionName: str = ""
    """操作名称"""
    sourceComponentId: str = ""
    """来源组件ID"""
    formContext: dict[str, Any] = Field(default_factory=dict)
    """表单上下文数据"""
    interactionJson: str = ""
    """交互数据的JSON字符串"""

    @property
    def interaction(self) -> Any:
        """解析后的交互数据"""
        try:
            return json.loads(self.interactionJson or "null")
        except ValueError:
            return None


class TipNoticeDetail(BaseNotice):
    """群提示事件"""

    content: str
    """群提示消息内容"""
    sender: Sender
    """发送者信息(一般为操作者信息)"""

    @model_validator(mode="before")
    @classmethod
    def construct_tip_notice(cls, values: dict) -> dict:
        """从消息事件提取必要参数"""
        return {
            "time": values["message"]["sendTime"],
            "chatId": values["chat"]["chatId"],
            "chatType": values["chat"]["chatType"],
            "content": values["message"]["content"]["text"],
            "userId": values["sender"]["senderId"],
            "sender": values["sender"],
        }


class BaseTextContent(TypedDict):
    """基础文本消息内容"""

    text: str
    """文本内容"""
    at: NotRequired[list[str]]
    """提及用户id列表"""


BASE_TEXT_TYPE = Literal["text", "markdown", "html"]
