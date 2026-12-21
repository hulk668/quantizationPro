"""兼容旧代码的导入路径：飞书推送已切换为钉钉推送。

新代码请直接使用 utils.dingtalk_notifier.DingTalkNotifier。
"""
from utils.dingtalk_notifier import DingTalkNotifier

# 旧名称保留为别名，任何历史调用都会实际走钉钉机器人
FeishuNotifier = DingTalkNotifier

__all__ = ["FeishuNotifier", "DingTalkNotifier"]
