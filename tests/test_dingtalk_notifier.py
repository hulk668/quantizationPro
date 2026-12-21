"""钉钉机器人通知模块测试"""
import urllib.parse

from utils.dingtalk_notifier import (
    DingTalkNotifier,
    feishu_card_to_markdown,
    split_markdown,
)


def test_feishu_card_to_markdown():
    card = {
        "header": {"title": {"tag": "plain_text", "content": "📊 每日推送"}},
        "elements": [
            {"tag": "div", "text": {"tag": "lark_md", "content": "**概要**"}},
            {"tag": "hr"},
            {"tag": "div", "text": {"tag": "lark_md", "content": "🟢 600000 浦发银行"}},
        ],
    }
    title, text = feishu_card_to_markdown(card)
    assert title == "📊 每日推送"
    assert "## 📊 每日推送" in text
    assert "**概要**" in text
    assert "---" in text
    assert "🟢 600000 浦发银行" in text


def test_build_url_adds_signature():
    notifier = DingTalkNotifier(
        "https://oapi.dingtalk.com/robot/send?access_token=abc",
        "SECtestsecret",
    )
    url = notifier._build_url()
    assert "access_token=abc" in url
    assert "&timestamp=" in url
    assert "&sign=" in url
    assert urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["sign"][0]


def test_send_text_payload_and_result(monkeypatch):
    captured = {}

    class FakeResp:
        def json(self):
            return {"errcode": 0, "errmsg": "ok"}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return FakeResp()

    monkeypatch.setattr("utils.dingtalk_notifier.requests.post", fake_post)
    notifier = DingTalkNotifier("https://oapi.dingtalk.com/robot/send?access_token=abc")
    assert notifier.send_text("hello") is True
    assert captured["json"] == {"msgtype": "text", "text": {"content": "hello"}}


def test_send_card_chunking(monkeypatch):
    sent = []

    class FakeResp:
        def json(self):
            return {"errcode": 0, "errmsg": "ok"}

    def fake_post(url, json, timeout):
        sent.append(json["markdown"])
        return FakeResp()

    monkeypatch.setattr("utils.dingtalk_notifier.requests.post", fake_post)
    monkeypatch.setattr("utils.dingtalk_notifier.MAX_MARKDOWN_CHARS", 60)
    card = {
        "header": {"title": {"content": "测试"}},
        "elements": [
            {"tag": "div", "text": {"content": f"第{i}行内容" * 3}}
            for i in range(10)
        ],
    }
    notifier = DingTalkNotifier("https://oapi.dingtalk.com/robot/send?access_token=abc")
    assert notifier.send_card(card) is True
    assert len(sent) > 1


def test_split_markdown_keeps_lines_intact():
    text = "\n".join([f"line-{i}" for i in range(100)])
    chunks = split_markdown(text, 50)
    assert len(chunks) > 1
    assert "\n".join(chunks) == text
