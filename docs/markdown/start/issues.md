# 常见问题 (FAQ)

本页收集了用户在使用 `nonebot-adapter-yunhu` 时可能遇到的一些常见问题及其解决方案。

---

### Q1: 机器人配置正确，但收不到任何消息，也没有任何反应。

**确认接收方式**:

- 自 `0.2.0` 起默认使用 WebSocket。若您是从旧版本升级且仍在使用 webhook，请在配置中添加 `"connection_type": "webhook"`。

**WebSocket 模式**:

- 检查启动日志是否出现 `connected [websocket]`。
- 驱动器需包含 WebSocket 客户端，如 `DRIVER=~httpx+~websockets`，否则启动时会报错。
- 日志出现 `WebSocket 鉴权失败(HTTP 401)` 或 `code=1003` 表示 Token 无效，请检查 Token。

**Webhook 模式**:

- 在云湖平台的机器人后台，仔细检查您填写的「订阅地址」是否正确。它应该是 `http(s)://你的公网地址:端口/yunhu/app_id` 的完整形式。
- `app_id` 未填写时，启动日志会打印实际的上报地址 `webhook 上报地址: /yunhu/xxx`，请以此为准。

**检查事件订阅**:

- 在云湖后台，确认您已经勾选了需要接收的事件，特别是「消息事件」。两种接收方式都受此开关控制。

---

### Q2: 机器人可以收到消息，但发送图片或文件失败。

- **文件大小限制**: 您尝试发送的文件可能超过了云湖平台的大小限制。请尝试发送一个较小的文件。

::: tip
图片最大大小为 10MB, 文件和视频最大大小为 20MB。
:::

---

### Q2.1: 上传文件时提示 `Invalid image type`

适配器使用 [puremagic](https://github.com/cdgriffith/puremagic) 根据文件头识别文件类型。

`upload_image` 仅接受 jpeg / png / gif / webp / bmp / tiff / svg / ico 图片，请确认传入的数据确实是图片，而不是网页或错误信息。

---

### Q3: 如何在我的插件中调用云湖特有的 API？

**A:** 您可以通过 `bot` 对象实例来访问适配器封装的所有 API 方法。

- **示例**: 在您的插件中，您可以通过 `bot` 来获取当前的 `Bot` 实例，然后调用其上的方法。

```python
from nonebot import on_command
from nonebot.adapters.yunhu import Message
from nonebot.plugin import PluginMetadata

__plugin_meta__ = PluginMetadata(
    name="只是测试",
    description="",
    usage="""
    123
    """.strip()
)


aya = on_command("t", priority=5, block=True)


@aya.handle()
async def _(bot):
  result = await bot.get_user_info("123456")

### 如果想要语法提示器可以正常提示bot对象所具有的APi，可以这样写
from nonebot.adapters.yunhu import Bot

@aya.handle()
async def _(bot: Bot):
  result = await bot.get_user_info("123456")
```

- 关于所有可用的 API 方法，请参考 [**开发文档 / APIs**](./../dev/apis.md) 章节。
