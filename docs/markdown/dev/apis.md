# APIs

## 获取 Bot 实例

以下所有 bot 均通过这样获取：

```python
matcher = on_xxx(...)

@matcher.handle()
async def _(bot):
  ...
```

更高级的方法是读取 `current_bot` 变量，因为获取到的都是同一个 bot，在此不再举例

## 基础方法

### _method_ get_msgs

获取消息列表

```python
async def get_msgs(
  self, chat_id: str, chat_type:  Literal["user", "group"], **params: Any
) -> list[Reply]:
```

#### 参数

- `chat_id`: 获取消息对象 ID
  - 用户: 使用 `userId`
  - 群: 使用 `groupId`
- `chat_type`: 获取消息对象类型
  - 用户: `user`
  - 群: `group`
- `message_id`(`str`): (可选)起始消息 ID，不填时可以配合 `before` 参数返回最近的 N 条消息
- `before`(`int`): (可选) 指定消息 ID 前 N 条，默认 0 条
- `after`(`int`): (可选) 指定消息 ID 后 N 条，默认 0 条

#### 返回

- `list[Reply]` 消息对象列表

### _method_ get_msg

获取指定消息

```python
async def get_msg(
    self, message_id: str, chat_id: str, chat_type: Literal["group", "user", "bot"]
) -> Reply:
```

#### 参数

- `message_id`: 消息 ID
- `chat_id`: 获取消息对象 ID
  - 用户: 使用 `userId`
  - 群: 使用 `groupId`
- `chat_type`: 获取消息对象类型
  - 用户: `user`
  - 机器人: `bot`(自动转为`user`,请不要使用此类型，仅作兼容)
  - 群: `group`

#### 返回

- `Reply` 消息对象

#### 异常

- `ActionFailed`: 消息不存在

### _method_ delete_msg

撤回指定消息

```python
async def delete_msg(
    self, message_id: str, chat_id: str, chat_type: Literal["user", "group"]
):
```

#### 参数

- `message_id`: 撤回消息的 ID
- `chat_id`: 撤回消息对象 ID
  - 用户: 使用 `userId`
  - 群: 使用 `groupId`
- `chat_type`: 撤回消息对象类型
  - 用户: `user`
  - 群: `group`

### _method_ edit_msg

编辑消息

```python
async def edit_msg(
    self,
    message_id: str,
    recvId: str,
    recvType: Literal["user", "group"],
    content: Union[BaseTextContent, dict[str, Any]],
    content_type: Union[BASE_TEXT_TYPE, Literal["image", "file"]],
):
```

#### 参数

- `message_id`: 编辑消息的 ID
- `recvId`: 编辑消息对象 ID
  - 用户: 使用 `userId`
  - 群: 使用 `groupId`
- `recvType`: 编辑消息对象类型
  - 用户: `user`
  - 群: `group`
- `content`: 新消息内容, 文本类字典结构参考类 `BaseTextContent`，图片/文件参考发送消息的 `Content` 对象
- `content_type`: 新消息内容类型(`text`/`markdown`/`html`/`image`/`file`)

### _method_ get_group_info

获取群信息（非官方接口，机器人不在群内也可查询公开资料）

```python
async def get_group_info(self, group_id: str):
```

#### 参数

- `group_id`: 群 ID

#### 返回

- `GroupInfo` 群信息

### _method_ get_user_info

获取用户信息

```python
async def get_user_info(self, user_id: str):
```

#### 参数

- `user_id`: 用户 ID

#### 返回

- `UserInfo` 用户信息

### _method_ set_group_board

设置群看板

```python
async def set_group_board(
    self,
    content: str,
    content_type: BASE_TEXT_TYPE,
    group_id: str,
    memberId: Optional[str] = None,
    expire_time: int = 0,
):
```

#### 参数

- `content`: 看板内容
- `content_type`: 看板内容类型(`text`/`markdown`/`html`)
- `group_id`: 群 ID
- `memberId`: 成员 ID(可为指定成员设置，留空则全局设置)
- `expire_time`: 看板过期时间(0 为不过期)

#### 返回

- `BoardResponse`

### _method_ dismiss_group_board

移除群看板

```python
async def dismiss_group_board(
    self,
    group_id: str,
    memberId: Optional[str] = None,
):
```

#### 参数

- `group_id`: 群 ID
- `memberId`: 成员 ID (可为指定成员取消，留空则全部取消)

#### 返回

- `BoardResponse`

### _method_ set_user_board

设置用户看板

```python
async def set_user_board(
    self,
    content: str,
    content_type: BASE_TEXT_TYPE,
    user_id: str,
    expire_time: int = 0,
):
```

#### 参数

- `content`: 看板内容
- `content_type`: 看板内容类型(`text`/`markdown`/`html`)
- `user_id`: 用户 ID
- `expire_time`: 看板过期时间(0 为不过期)

#### 返回

- `BoardResponse`

### _method_ dismiss_user_board

移除用户看板

```python
async def dismiss_user_board(
    self,
    user_id: str,
):
```

#### 参数

- `user_id`: 用户 ID

#### 返回

- `BoardResponse`

### _method_ set_all_board

设置全局看板

```python
async def set_all_board(
    self,
    content: str,
    content_type: BASE_TEXT_TYPE,
    expire_time: int = 0,
):
```

#### 参数

- `content`: 看板内容
- `content_type`: 看板内容类型(`text`/`markdown`/`html`)
- `expire_time`: 看板过期时间(0 为不过期)

#### 返回

- `BoardResponse`

### _method_ dismiss_all_board

移除全局看板

```python
async def dismiss_all_board(self):
```

#### 返回

- `BoardResponse`

## 机器人与群管理

以下方法对应 [云湖官方开放平台文档](https://www.yhchat.com/document-v2/) 中的接口。

### _method_ get_self_info

获取当前机器人信息（停用与封禁状态）

```python
async def get_self_info(self) -> OpenBotInfo:
```

#### 返回

- `OpenBotInfo`: `data` 包含 `botId`、`nickname`、`avatarUrl`、`introduction`、`isStop`、`isBanned`、`banEndTime`、`banReason`

### _method_ get_bot_groups

分页获取机器人所在的群

```python
async def get_bot_groups(self, page: int = 1, size: int = 20) -> BotGroupsResponse:
```

#### 参数

- `page`: 页码，范围 1–1000000
- `size`: 每页条数，范围 1–100

#### 返回

- `BotGroupsResponse`: `data.list` 为 `BotGroup`（`groupId`/`name`/`avatarUrl`）列表，`data.total` 为总数

### _method_ get_group_detail

获取群信息及机器人在群内的管理权限（要求机器人在群内）

```python
async def get_group_detail(self, group_id: str) -> GroupDetail:
```

#### 返回

- `GroupDetail`: `data.permissions` 包含 `allowEditGroupInfo`、`allowGagMember`、`allowRemoveMember`、`allowGroupTagManage`、`allowGetGroupMembers`（0/1）

### _method_ get_group_members

分页获取群成员列表

::: warning
需要群主或管理员在群内机器人权限设置中开启「允许获取群成员列表」，默认关闭。
:::

```python
async def get_group_members(
    self, group_id: str, page: int = 1, size: int = 20
) -> GroupMembersResponse:
```

#### 返回

- `GroupMembersResponse`: `data.list` 为 `GroupMember`（`userId`/`nickname`/`groupNickname`/`avatarUrl`/`userLevel`）列表

### _method_ batch_send_msg

批量发送消息

```python
async def batch_send_msg(
    self,
    receive_type: Literal["group", "user"],
    receive_ids: list[str],
    content: dict[str, Any],
    content_type: str,
) -> ApiResponse:
```

#### 参数

- `receive_type`: 接收对象类型(`user`/`group`)
- `receive_ids`: 接收对象 ID 列表
- `content`: 消息内容，可由 `Message(...).serialize()` 生成
- `content_type`: 消息类型(`text`/`image`/`file`/`markdown`/`html`)

#### 示例

```python
from nonebot.adapters.yunhu import Message

content, content_type = Message("大家好").serialize()
await bot.batch_send_msg("user", ["123", "456"], content, content_type)
```

### _method_ gag_member

群内禁言 / 解除禁言，需要「允许禁言用户」权限

```python
async def gag_member(self, group_id: str, user_id: str, duration: int) -> ApiResponse:
```

#### 参数

- `duration`: 禁言时长（秒）
  - `0`: 解除禁言
  - `600` / `3600` / `21600` / `43200`: 10 分钟 / 1 小时 / 6 小时 / 12 小时
  - `-1`: 永久禁言

### _method_ remove_group_member

移除群成员，需要「允许移除群成员」权限

```python
async def remove_group_member(self, group_id: str, user_id: str) -> ApiResponse:
```

### _method_ set_group_msg_type_limit

控制群内允许发送的消息类型，需要「允许修改群信息」权限

```python
async def set_group_msg_type_limit(
    self, group_id: str, types: Union[str, list[str], None] = None
) -> ApiResponse:
```

#### 参数

- `types`: 允许的类型，如 `["text", "image"]` 或 `"text,image"`；为空表示不限制
  - 可选值: `text` / `image` / `markdown` / `file` / `post` / `expression` / `html` / `video` / `audio` / `liveAudio`

### 群标签管理

需要「允许管理群标签」权限。

```python
async def get_group_tags(self, group_id: str) -> GroupTagListResponse:
async def create_group_tag(
    self, group_id: str, tag: str,
    color: Optional[str] = None, desc: Optional[str] = None, sort: Optional[int] = None,
) -> ApiResponse:
async def edit_group_tag(
    self, group_id: str, tag: str, new_tag: Optional[str] = None,
    color: Optional[str] = None, desc: Optional[str] = None, sort: Optional[int] = None,
) -> ApiResponse:
async def delete_group_tag(self, group_id: str, tag: str) -> ApiResponse:
async def add_user_tag(self, group_id: str, user_id: str, tag: str) -> ApiResponse:
async def remove_user_tag(self, group_id: str, user_id: str, tag: str) -> ApiResponse:
```

#### 参数

- `tag`: 标签名称，最长 9 个字符
- `color`: 标签颜色，格式为 `#RRGGBB`
- `desc`: 标签描述
- `sort`: 排序值，值越小越靠前
- `new_tag`: 新的标签名称（仅修改时使用）

## 高级方法

### _method_ call_api

::: tip
若不知道这个方法的作用请不要调用
:::
调用 云湖 协议 API

```python
async def call_api(self, api: str, **data) -> Any:
```

#### 参数

- `api: str`: API 名称或自定义 URL
- `**data: Any`: API 参数

#### 返回

- `Any`: API 调用返回数据

#### 异常

- `NetworkError`: 网络错误
- `ActionFailed`: API 调用失败

### _method_ send_msg

::: warning
此为发送消息底层 API，不建议使用此方法，请使用 `matcher.send()`
:::

发送消息

```python
async def send_msg(
    self,
    receive_type: Literal["group", "user"],
    receive_id: str,
    content: dict[str, Any],
    content_type: str,
    parent_id: Optional[str] = None,
):
```

#### 参数

- `receive_type`: 接收对象类型
  - 用户: `user`
  - 群: `group`
- `receive_id`: 接收对象 ID
- `content`: 消息内容
- `content_type`: 消息内容类型(`text`/`image`/`video`/`file`/`markdown`/`html`)
- `parent_id`: 引用消息 ID(可选)

#### 返回

- `SendMsgResponse`

### _method_ send

::: tip
这里是调用`matcher.send()`时，内部实际调用的方法。`await bot.send(event, ..)`与`await matcher.send(..)`
实际作用相同，不过一般为了省事不导入`event`对象和便于管理，都使用`await matcher.send(..)`
:::

根据 `event` 向触发事件的主体回复消息。

```python
@override
async def send(  # pyright: ignore[reportIncompatibleMethodOverride]
    self,
    event: Event,
    message: Union[str, Message, MessageSegment],
    **kwargs: Any,
) -> Any:
```

#### 参数

- `event`: Event 对象
- `message`: 要发送的消息
- `at_sender`: 是否 @ 事件主体
- `reply_to`: 是否引用回复事件主体的消息；传入消息 ID 时引用该消息
- `kwargs`: 其他参数

#### 返回

API 调用返回数据

#### 异常

- `ValueError`: 缺少 `user_id`, `group_id`
- `NetworkError`: 网络错误
- `ActionFailed`: API 调用失败

### _method_ upload_file

上传文件

```python
async def upload_file(
    self,
    src: Union[str, bytes, Path],
):
```

#### 参数

- `src`: 文件资源地址,支持 url, bytes, Path

#### 返回

- `tuple[str, str]`: (文件链接,文件key)

### _method_ upload_video

上传视频

```python
async def upload_video(
    self,
    src: Union[str, bytes, Path],
):
```

#### 参数

- `src`: 视频资源地址,支持 url, bytes, Path

#### 返回

- `tuple[str, str]`: (视频链接,视频key)

### _method_ upload_image

上传图片

```python
async def upload_image(
    self,
    src: Union[str, bytes, Path],
):
```

#### 参数

- `src`: 图片资源地址,支持 url, bytes, Path

#### 返回

- `tuple[str, str]`: (图片链接,图片key)

#### 异常

- `ValueError`: 无法识别为支持的图片类型(jpeg/png/gif/webp/bmp/tiff/svg/ico)

::: tip
文件类型通过 [puremagic](https://github.com/cdgriffith/puremagic) 根据文件头识别。
图片最大 10MB，文件和视频最大 20MB。
:::
