# 事件 (Events)

`nonebot-adapter-yunhu` 负责接收来自云湖平台的事件（WebSocket 或 Webhook，两种方式的事件结构完全一致）。

本页将详细说明云湖事件与 Nonebot 事件之间的对应关系。

您可以在插件中通过依赖注入来监听这些事件。

::: tip
监听响应器的使用请参考 Nonebot 文档，这里只是一种极其简单的示范
:::
例如：

```python
#  监听通知事件
matcher = on_notice()

@matcher.handle()
async def _(event: GroupJoinNoticeEvent): # 仅监听新成员加入群聊
    await matcher.send(MessageSegment.markdown(f"> ![image]({event.event.avatarUrl})\n\n`{event.event.nickname}` 加入了我们..."))

# 监听消息事件
aya = on_message()
@aya.handle()
async def _(event: MessageEvent): # 任意消息均会触发此响应器
  ...

com = on_command("aya", block=True, priority=5)
@com.handle()
async def _(event: InstructionMessageEvent): # 仅斜线指令会触发
  ...



ovo = on_command("ovo", block=True, priority=5)
@com.handle()
async def _(event: GroupMessageEvent): # 仅群消息会触发
  ...
## 不建议这样监听群消息，可以使用rule来过滤群消息
```

## 消息事件 (`MessageEvent`)

| 云湖事件类型                  | Nonebot 事件                   | Nonebot 事件类            | 触发时机                   |
| :---------------------------- | :----------------------------- | :------------------------ | :------------------------- |
| `message.receive.normal`      | `message.receive.normal.group` | `GroupMessageEvent`       | 收到群组消息               |
| `message.receive.normal`      | `message.receive.normal.bot`   | `PrivateMessageEvent`     | 收到私聊消息               |
| `message.receive.instruction` | `message.receive.instruction`  | `InstructionMessageEvent` | 用户触发了机器人的斜线指令 |

## 通知事件 (`NoticeEvent`)

| 云湖事件类型             | Nonebot 事件           | Nonebot 事件类             | 触发时机                   |
| :----------------------- | :--------------------- | :------------------------- | :------------------------- |
| `message.receive.normal` | `group.tip`            | `TipNoticeEvent`           | 群成员被设置为管理员       |
| `bot.followed`           | `bot.followed`         | `BotFollowedNoticeEvent`   | 用户添加机器人到通讯录     |
| `bot.unfollowed`         | `bot.unfollowed`       | `BotUnfollowedNoticeEvent` | 用户从通讯录删除机器人     |
| `group.join`             | `group.join`           | `GroupJoinNoticeEvent`     | 新成员加入群组             |
| `group.leave`            | `group.leave`          | `GroupLeaveNoticeEvent`    | 成员退出群组               |
| `button.report.inline`   | `button.report.inline` | `ButtonReportNoticeEvent`  | 用户点击了消息中的内联按钮 |
| `bot.shortcut.menu`      | `bot.shortcut.menu`    | `ShortcutMenuNoticeEvent`  | 用户点击了聊天框上方的快捷菜单 |
| `bot.setting`            | `bot.setting`          | `BotSettingNoticeEvent`    | 群内机器人设置被修改       |
| `a2ui.button.report`     | `a2ui.button.report`   | `A2UIButtonReportNoticeEvent` | 用户在 A2UI 交互卡片中提交表单或点击按钮 |

::: tip
- `BotSettingNoticeEvent` 没有触发用户，调用 `get_user_id()` 会抛出 `ValueError`。可通过 `event.event.settings` 获取解析后的设置字典。
- `A2UIButtonReportNoticeEvent` 可通过 `event.event.formContext` 获取表单数据，`event.event.interaction` 获取解析后的 `interactionJson`。
- 私聊场景下的通知事件 `event.event.chatType` 统一为 `user`（云湖原始值可能为 `bot` 或 `private`）。
- 未注册的新事件类型会以基类 `Event` 分发，不会被丢弃。
:::

## 事件去重

适配器会根据 `header.eventId` 对事件去重（缓存最近 2048 条），避免 WebSocket 重连或同时启用 webhook 时重复处理同一事件。

## 未支持的消息类型

对于适配器暂未解析的消息类型（如 `live_audio`、`live_video` 等），消息内容会被转换为 `[类型名]` 文本，原始内容保存在 `event.event.message.rawContent` 中。

## 关于指令消息

指令消息会自动拼接可能的参数

例如

1. 后台配置指令消息为 `每日发癫`
2. 客户端显示为 `/每日发癫`
3. 用户选中指令并输入参数 `Feng`
4. 后台收到消息为 `每日发癫 Feng`
5. 实际效果与用户直接发送 `每日发癫 Feng` 相同，指令消息只是让用户不用打指令了
