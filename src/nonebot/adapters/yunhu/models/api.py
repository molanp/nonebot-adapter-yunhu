from typing import Any, Generic, List, Literal, Optional, TypeVar
from pydantic import BaseModel, Field


class MsgInfo(BaseModel):
    msgId: str
    """消息ID"""
    recvId: str
    """	接收消息对象ID"""
    recvType: Literal["group", "user"]
    """接收对象类型"""


class DataDetail(BaseModel):
    messageInfo: MsgInfo


class SendMsgResponse(BaseModel):
    code: int
    """状态码， 1 表示成功"""
    data: Optional[DataDetail] = None
    """响应数据"""
    msg: str
    """返回信息"""


class Bot(BaseModel):
    """
    机器人信息模型

    包含机器人的基本信息、配置和状态
    """

    id: int
    """机器人在数据库中的序列"""
    botId: str
    """机器人唯一标识"""
    nickname: str
    """机器人昵称"""
    nicknameId: int
    """昵称ID"""
    avatarId: int
    """头像ID"""
    avatarUrl: str
    """头像URL地址"""
    token: str
    """机器人令牌"""
    link: str
    """链接"""
    introduction: str
    """机器人简介"""
    createBy: str
    """创建者ID"""
    createTime: int
    """创建时间戳"""
    headcount: int
    """使用人数"""
    private: int
    """是否私有 (0:公开, 1:私有)"""
    uri: str
    """机器人URI"""


class BotInfoData(BaseModel):
    """
    响应数据模型

    包装机器人信息的容器
    """

    bot: Bot
    """机器人信息对象"""


class BotInfo(BaseModel):
    """
    机器人信息响应模型

    API返回的完整机器人信息结构
    """

    code: int
    """响应状态码 (1表示成功)"""
    data: Optional[BotInfoData] = None
    """响应数据内容"""
    msg: str
    """响应消息描述"""


class Group(BaseModel):

    id: int
    """群聊在数据库中的序列"""
    groupId: str
    """群聊ID"""
    name: str
    """群聊名称"""
    introduction: str
    """群聊简介"""
    createBy: str
    """创建者ID"""
    createTime: int
    """创建时间戳"""
    avatarId: int
    """群聊头像ID"""
    avatarUrl: str
    """群聊头像URL"""
    headcount: int
    """群人数"""
    readHistory: int
    """是否允许新成员获取以前的历史消息"""
    category: str
    """群聊分类"""
    uri: str
    """机器人URI"""


class GroupInfoData(BaseModel):
    """
    响应数据模型

    包装群组信息的容器
    """

    group: Group
    """群组信息对象"""


class GroupInfo(BaseModel):
    """
    群组信息模型

    包含群组的基本信息
    """

    code: int
    """响应状态码 (1表示成功)"""
    data: Optional[GroupInfoData] = None
    """响应数据内容"""
    msg: str
    """响应消息描述"""


class UserMedal(BaseModel):
    """
    用户勋章模型

    包含用户勋章信息
    """

    id: int
    """勋章ID"""
    name: str
    """勋章名称"""
    desc: str
    """勋章描述"""
    imageUrl: str
    """勋章图像URL?"""
    sort: int
    """排序"""


class User(BaseModel):

    userId: str
    """用户ID"""
    nickname: str
    """用户名"""
    avatarUrl: str
    """用户头像URL"""
    registerTime: int
    """注册时间戳"""
    registerTimeText: str
    """注册时间文本"""
    onLineDay: int
    """在线天数"""
    continuousOnLineDay: int
    """连续在线天数"""
    medals: list[UserMedal]
    """用户勋章信息"""
    isVip: int
    """是否为VIP (0:否, 1:是)"""


class UserInfoData(BaseModel):
    """
    响应数据模型

    包装用户信息的容器
    """

    user: User
    """用户信息对象"""


class UserInfo(BaseModel):
    """
    用户信息模型

    包含用户基本信息
    """

    code: int
    """响应状态码 (1表示成功)"""
    data: Optional[UserInfoData] = None
    """响应数据内容"""
    msg: str
    """响应消息描述"""


class BoardData(BaseModel):
    """
    设置看板数据结果模型

    包含设置看板结果信息
    """

    successCount: int
    """成功设置的看板数量"""


class BoardResponse(BaseModel):
    """
    设置看板响应模型

    API返回的设置看板结果
    """

    code: int
    """响应状态码 (1表示成功)"""
    data: Optional[BoardData] = None
    """响应数据内容"""
    msg: str
    """响应消息描述"""


T = TypeVar("T")


class ApiResponse(BaseModel):
    """官方开放接口通用响应"""

    code: int
    """状态码， 1 表示成功"""
    msg: str = ""
    """返回信息"""
    data: Any = None
    """返回数据"""


class OpenBotInfoData(BaseModel):
    """(官方接口) 当前 token 对应的机器人信息"""

    botId: str
    """机器人 ID"""
    nickname: str = ""
    """机器人名称"""
    avatarUrl: str = ""
    """头像 URL"""
    introduction: str = ""
    """简介"""
    isStop: int = 0
    """停用状态：0 正常，1 停用"""
    isBanned: bool = False
    """当前是否处于封禁状态"""
    banEndTime: int = 0
    """封禁结束的 Unix 秒时间戳；永久封禁为 0"""
    banReason: str = ""
    """当前封禁原因"""


class OpenBotInfo(BaseModel):
    """(官方接口) 获取机器人信息响应"""

    code: int
    msg: str = ""
    data: Optional[OpenBotInfoData] = None


class BotGroup(BaseModel):
    """机器人所在群"""

    groupId: str
    """群 ID"""
    name: str = ""
    """群名称"""
    avatarUrl: str = ""
    """群头像 URL"""


class PageData(BaseModel, Generic[T]):
    """分页数据"""

    list: List[T] = Field(default_factory=lambda: [])
    """数据列表"""
    total: int = 0
    """总数"""
    page: int = 1
    """当前页码"""
    size: int = 20
    """每页条数"""


class BotGroupsResponse(BaseModel):
    """获取机器人所在群列表响应"""

    code: int
    msg: str = ""
    data: Optional[PageData[BotGroup]] = None


class GroupPermissions(BaseModel):
    """机器人在群内的管理权限，0 未授权，1 已授权"""

    allowEditGroupInfo: int = 0
    """是否允许修改群信息"""
    allowGagMember: int = 0
    """是否允许禁言成员"""
    allowRemoveMember: int = 0
    """是否允许移除成员"""
    allowGroupTagManage: int = 0
    """是否允许管理群标签"""
    allowGetGroupMembers: int = 0
    """是否允许获取群成员列表"""


class GroupDetailData(BaseModel):
    """(官方接口) 群信息"""

    groupId: str
    """群 ID"""
    name: str = ""
    """群名称"""
    avatarUrl: str = ""
    """群头像 URL"""
    introduction: str = ""
    """群简介"""
    headcount: int = 0
    """群人数"""
    msgTypeLimit: str = ""
    """逗号分隔的消息类型数字 ID；空字符串表示无限制"""
    isBanned: bool = False
    """当前是否处于封禁状态"""
    banEndTime: int = 0
    """封禁结束的 Unix 秒时间戳；永久封禁为 0"""
    banReason: str = ""
    """当前封禁原因"""
    permissions: GroupPermissions = Field(default_factory=GroupPermissions)
    """当前机器人在该群的管理权限"""


class GroupDetail(BaseModel):
    """(官方接口) 获取群信息响应"""

    code: int
    msg: str = ""
    data: Optional[GroupDetailData] = None


class GroupMember(BaseModel):
    """群成员"""

    userId: str
    """用户 ID"""
    nickname: str = ""
    """账号昵称"""
    groupNickname: str = ""
    """群昵称，未设置时为空字符串"""
    avatarUrl: str = ""
    """头像 URL"""
    userLevel: str = "member"
    """群成员角色：owner 群主、admin 管理员、member 普通成员"""


class GroupMembersResponse(BaseModel):
    """获取群成员列表响应"""

    code: int
    msg: str = ""
    data: Optional[PageData[GroupMember]] = None


class GroupTag(BaseModel):
    """群标签"""

    tag: str
    """标签名称"""
    desc: str = ""
    """标签描述"""
    color: str = ""
    """标签颜色"""
    sort: int = 0
    """排序值"""


class GroupTagListData(BaseModel):
    list: List[GroupTag] = Field(default_factory=lambda: [])


class GroupTagListResponse(BaseModel):
    """获取群标签列表响应"""

    code: int
    msg: str = ""
    data: Optional[GroupTagListData] = None
