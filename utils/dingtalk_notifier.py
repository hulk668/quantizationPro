"""钉钉机器人通知（支持加签）"""
import base64
import hashlib
import hmac
import logging
import time
import urllib.parse

import requests

logger = logging.getLogger(__name__)

# 钉钉 markdown 单条消息长度上限约 20000 字符，留出余量避免被截断/拒收
MAX_MARKDOWN_CHARS = 12000


def _extract_text(obj) -> str:
    """递归提取飞书卡片元素中的文本内容"""
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, (int, float)):
        return str(obj)
    if isinstance(obj, dict):
        for key in ("content", "text"):
            if key in obj:
                return _extract_text(obj[key])
        return ""
    if isinstance(obj, (list, tuple)):
        return "\n".join(filter(None, (_extract_text(item) for item in obj)))
    return str(obj)


def feishu_card_to_markdown(card_json) -> tuple:
    """
    将项目原有的飞书交互式卡片 JSON 转换为钉钉 markdown 消息。

    返回: (title, markdown_text)
    这样各业务模块里的卡片构造函数无需改动，推送渠道切换对上层透明。
    """
    if isinstance(card_json, str):
        return "量化推送", card_json
    if not isinstance(card_json, dict):
        return "量化推送", str(card_json)

    header = card_json.get("header") or {}
    title = _extract_text((header.get("title") or {}).get("content")) or "量化推送"
    # 钉钉 title 用于会话列表预览，不能过长
    preview_title = title.replace("\n", " ")[:40]

    parts = [f"## {title}", ""]
    for element in card_json.get("elements") or []:
        if not isinstance(element, dict):
            continue
        tag = element.get("tag")
        if tag == "hr":
            parts.append("\n---\n")
            continue
        text = _extract_text(element)
        if text:
            parts.append(text)
            parts.append("")

    return preview_title, "\n".join(parts).strip()


def split_markdown(text: str, limit: int = None) -> list:
    """按行切分超长 markdown，尽量不在行中间断开"""
    limit = limit or MAX_MARKDOWN_CHARS
    if len(text) <= limit:
        return [text]

    chunks = []
    current = []
    current_len = 0
    for line in (text or "").split("\n"):
        line_len = len(line) + 1
        if line_len > limit:
            if current:
                chunks.append("\n".join(current))
                current, current_len = [], 0
            for start in range(0, len(line), limit):
                chunks.append(line[start:start + limit])
            continue
        if current and current_len + line_len > limit:
            chunks.append("\n".join(current))
            current, current_len = [], 0
        current.append(line)
        current_len += line_len
    if current:
        chunks.append("\n".join(current))
    return chunks


class DingTalkNotifier:
    """钉钉自定义机器人推送，支持加签校验"""

    def __init__(self, webhook_url: str = "", secret: str = ""):
        self.webhook_url = (webhook_url or "").strip()
        self.secret = (secret or "").strip()

    def _build_url(self) -> str:
        """按钉钉规范生成 timestamp + sign 查询参数"""
        if not self.secret:
            return self.webhook_url
        timestamp = str(round(time.time() * 1000))
        string_to_sign = f"{timestamp}\n{self.secret}"
        hmac_code = hmac.new(
            self.secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        separator = "&" if "?" in self.webhook_url else "?"
        return f"{self.webhook_url}{separator}timestamp={timestamp}&sign={sign}"

    def _post(self, payload: dict) -> bool:
        if not self.webhook_url:
            logger.warning("钉钉 webhook_url 未配置")
            return False
        try:
            resp = requests.post(self._build_url(), json=payload, timeout=10)
            result = resp.json()
            if result.get("errcode") == 0:
                logger.info("钉钉推送成功")
                return True
            logger.error("钉钉推送失败: %s", result)
            return False
        except Exception as e:
            logger.error("钉钉推送异常: %s", e)
            return False

    def send_text(self, text: str) -> bool:
        return self._post({"msgtype": "text", "text": {"content": text}})

    def send_markdown(self, title: str, text: str) -> bool:
        return self._post({
            "msgtype": "markdown",
            "markdown": {"title": title or "量化推送", "text": text},
        })

    def send_post(self, title: str, content_lines: list) -> bool:
        """兼容原飞书 send_post 接口：多行文本以 markdown 发送"""
        lines = []
        for line in content_lines or []:
            if isinstance(line, (list, tuple)):
                lines.append("".join(_extract_text(seg) for seg in line))
            else:
                lines.append(_extract_text(line))
        return self.send_markdown(title, "\n\n".join(filter(None, lines)))

    def send_card(self, card_json: dict) -> bool:
        """兼容原飞书 send_card 接口：飞书卡片自动转为钉钉 markdown"""
        title, text = feishu_card_to_markdown(card_json)
        return self._send_markdown_chunked(title, text)

    def _send_markdown_chunked(self, title: str, text: str) -> bool:
        chunks = split_markdown(text)
        if len(chunks) <= 1:
            return self.send_markdown(title, chunks[0] if chunks else title)
        total = len(chunks)
        success = True
        for index, chunk in enumerate(chunks, 1):
            if not self.send_markdown(f"{title} ({index}/{total})", chunk):
                success = False
        return success
