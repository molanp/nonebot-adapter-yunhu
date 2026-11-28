import re
from typing import Optional

import puremagic

from nonebot.drivers import HTTPClientMixin, Request, Response
from nonebot.adapters import Adapter

from .exception import ApiNotAvailable, NetworkError

YUNHU_EMOJI_MAP = {
    "[.滑稽]": "🤪",
    "[.龇牙咧嘴]": "😬",
    "[.米饭]": "🍚",
    "[.喷嚏]": "🤧",
    "[.放声大哭]": "😭",
    "[.面条]": "🍜",
    "[.眉上扬]": "🤨",
    "[.吃惊]": "😮",
    "[.棒棒糖]": "🍭",
    "[.崇拜]": "🤩",
    "[.呼气]": "😮‍💨",
    "[.鸡尾酒]": "🍸",
    "[.思考]": "🤔",
    "[.缄默]": "😶",
    "[.干杯]": "🍻",
    "[.书呆]": "🤓",
    "[.大笑的猫]": "😸",
    "[.奶瓶]": "🍼",
    "[.说谎]": "🤥",
    "[.花痴的猫]": "😻",
    "[.爆米花]": "🍿",
    "[.笑歪]": "🤣",
    "[.奸笑的猫]": "😼",
    "[.礼物]": "🎁",
    "[.喜笑颜开]": "😊",
    "[.亲亲猫]": "😽",
    "[.蛋糕]": "🎂",
    "[.聚会笑脸]": "🥳",
    "[.生气的猫]": "😠",
    "[.彩带]": "🎉",
    "[.融化]": "🫠",
    "[.哭泣的猫]": "😿",
    "[.西红柿]": "🍅",
    "[.偷看]": "🫣",
    "[.头疼女]": "🤦‍♀️",
    "[.茄子]": "🍆",
    "[.斜嘴]": "🫤",
    "[.头疼男]": "🤦‍♂️",
    "[.葡萄]": "🍇",
    "[.咒骂]": "🤬",
    "[.摊手女]": "🤷‍♀️",
    "[.西瓜]": "🍉",
    "[.捂嘴笑]": "🤭",
    "[.摊手男]": "🤷‍♂️",
    "[.橘子]": "🍊",
    "[.呕吐]": "🤮",
    "[.捂嘴]": "🫢",
    "[.柠檬]": "🍋",
    "[.流汗]": "😅",
    "[.OK]": "👌",
    "[.香蕉]": "🍌",
    "[.无语]": "😶",
    "[.比心]": "🫰",
    "[.菠萝]": "🍍",
    "[.飞吻]": "😘",
    "[.点赞]": "👍",
    "[.红苹果]": "🍎",
    "[.墨镜]": "😎",
    "[.鼓掌]": "👏",
    "[.青苹果]": "🍏",
    "[.笑哭]": "😂",
    "[.保佑]": "🙏",
    "[.桃]": "🍑",
    "[.嘘]": "🤫",
    "[.握手]": "🤝",
    "[.樱桃]": "🍒",
    "[.委屈]": "🥲",
    "[.胜利]": "✌️",
    "[.草莓]": "🍓",
    "[.冷汗]": "😥",
    "[.击拳]": "👊",
    "[.上箭头️]": "⬆️",
    "[.斜眼]": "😉",
    "[.霸王龙]": "🦖",
    "[.下箭头️]": "⬇️",
    "[.羞涩微笑]": "🥰",
    "[.猪头]": "🐷",
    "[.左箭头]": "⬅️",
    "[.吐舌头]": "😋",
    "[.青蛙]": "🐸",
    "[.右箭头️]": "➡️",
    "[.松了口气]": "😮‍💨",
    "[.仓鼠]": "🐹",
    "[.按键1]": "1️⃣",
    "[.花痴]": "😍",
    "[.熊]": "🐻",
    "[.按键2]": "2️⃣",
    "[.得意]": "😏",
    "[.猫]": "🐱",
    "[.按键3]": "3️⃣",
    "[.羞涩亲亲]": "😚",
    "[.鸡]": "🐔",
    "[.按键4]": "4️⃣",
    "[.吐舌]": "😛",
    "[.小鸡破壳]": "🐣",
    "[.按键5]": "5️⃣",
    "[.单眼吐舌]": "😜",
    "[.小鸡]": "🐤",
    "[.按键6]": "6️⃣",
    "[.眯眼吐舌]": "😝",
    "[.龟]": "🐢",
    "[.按键7]": "7️⃣",
    "[.失望]": "😔",
    "[.热带鱼]": "🐠",
    "[.按键8]": "8️⃣",
    "[.担心]": "😟",
    "[.蜗牛]": "🐌",
    "[.按键9]": "9️⃣",
    "[.困]": "😴",
    "[.汉堡]": "🍔",
    "[.累]": "😩",
    "[.披萨]": "🍕",
}

# 预先计算表情 key 列表与匹配正则，避免在 decode_emoji 中重复构建
# 按长度降序，防止短 key 优先匹配并截断长 key
_EMOJI_KEYS = sorted(YUNHU_EMOJI_MAP.keys(), key=len, reverse=True)
_EMOJI_PATTERN = re.compile("|".join(re.escape(k) for k in _EMOJI_KEYS))


_PREFERRED_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/tiff": "tiff",
    "image/svg+xml": "svg",
    "application/zip": "zip",
    "audio/mpeg": "mp3",
    "video/mp4": "mp4",
    "video/quicktime": "mov",
}
"""MIME -> 规范扩展名(puremagic 对同一 MIME 可能返回 .jfif/.jpe 等别名)"""

_MIME_ALIASES: dict[str, str] = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
    "image/x-ms-bmp": "image/bmp",
    "image/x-bmp": "image/bmp",
    "image/vnd.microsoft.icon": "image/x-icon",
    "image/ico": "image/x-icon",
}
"""MIME 别名归一化"""

_GENERIC_MIMES = {"application/zip"}
"""多个候选置信度相同时优先选择的通用容器类型(如 PK 头无法区分 zip/docx/apk)"""


def _looks_like_svg(data: bytes) -> bool:
    head = data[:1024].lstrip().lower()
    return head.startswith(b"<svg") or (
        head.startswith(b"<?xml") and b"<svg" in data[:4096].lower()
    )


def guess_file_type(
    data: bytes, mime_prefix: str = ""
) -> tuple[Optional[str], Optional[str]]:
    """
    使用 puremagic 根据文件头猜测文件类型

    :param data: 文件内容
    :param mime_prefix: 仅考虑指定前缀的 MIME, 如 ``"image/"``
    :return: (不带点的扩展名, MIME), 无法识别时为 (None, None)
    """
    if not data:
        return None, None
    try:
        matches = puremagic.magic_string(data)
    except (puremagic.PureError, ValueError):
        matches = []

    candidates = [
        m
        for m in matches
        if m.extension
        and (not mime_prefix or _MIME_ALIASES.get(m.mime_type, m.mime_type).startswith(mime_prefix))
    ]
    # 有 MIME 的候选更可靠(无 MIME 的多为冷门格式, 容易误判)
    candidates = [m for m in candidates if m.mime_type] or candidates

    if not candidates:
        if mime_prefix in ("", "image/") and _looks_like_svg(data):
            return "svg", "image/svg+xml"
        return None, None

    best = max(m.confidence for m in candidates)
    top = [m for m in candidates if m.confidence == best]
    if len({m.mime_type for m in top}) > 1:
        top = [m for m in top if m.mime_type in _GENERIC_MIMES] or top

    mime = _MIME_ALIASES.get(top[0].mime_type, top[0].mime_type) or None
    if mime and mime in _PREFERRED_EXT:
        return _PREFERRED_EXT[mime], mime
    return top[0].extension.lstrip(".").lower(), mime


async def fetch_bytes(adapter: Adapter, url: str) -> bytes:
    """下载url资源，返回bytes"""
    
    request = Request(
        method="GET",
        url=url,
    )
    if not isinstance(adapter.driver, HTTPClientMixin):
        raise ApiNotAvailable
    try:
        response: Response = await adapter.driver.request(request)
    except Exception as e:
        raise NetworkError(f"Fail to fetch bytes: {e}") from e
    if isinstance(response.content, bytes):
        return response.content
    raise ValueError("Response content is not bytes")


__all__ = ["_EMOJI_KEYS", "_EMOJI_PATTERN", "fetch_bytes", "guess_file_type"]
