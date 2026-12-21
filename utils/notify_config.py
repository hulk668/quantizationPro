"""通知渠道配置读取：环境变量 > config/config.yaml > 内置默认值"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"

# 默认钉钉机器人配置。生产环境建议改用环境变量 DINGTALK_WEBHOOK / DINGTALK_SECRET
DEFAULT_WEBHOOK = "https://oapi.dingtalk.com/robot/send?access_token=7ed61125175f5e20b3af345f70576209231cf74af701a40002ed091c8c2013e0"
DEFAULT_SECRET = "SEC5bc9327cee68c68ce00f6277d42a14d916bddafe73bc070ddfa995c01ce1fb52"


def load_dingtalk_config(config_path=None) -> tuple:
    """
    读取钉钉机器人 (webhook_url, secret)。
    优先级：环境变量 > config/config.yaml > 内置默认值。
    路径基于项目根目录解析，脚本在任意工作目录下运行均可生效。
    """
    webhook = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    secret = os.environ.get("DINGTALK_SECRET", "").strip()

    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path

    try:
        if path.exists():
            import yaml
            cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            dingtalk_cfg = cfg.get("dingtalk", {}) or {}
            if not webhook:
                webhook = str(dingtalk_cfg.get("webhook_url") or "").strip()
            if not secret:
                secret = str(dingtalk_cfg.get("secret") or "").strip()
    except Exception:
        # 配置文件缺失或格式异常时回退到默认值，不影响推送主流程
        pass

    return webhook or DEFAULT_WEBHOOK, secret or DEFAULT_SECRET


def get_dingtalk_notifier(config_path=None):
    """构建钉钉通知器实例"""
    from utils.dingtalk_notifier import DingTalkNotifier
    webhook, secret = load_dingtalk_config(config_path)
    return DingTalkNotifier(webhook, secret)
