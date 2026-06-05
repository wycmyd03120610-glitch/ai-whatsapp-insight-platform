from collections import Counter
from typing import Iterable

from .models import Message


ISSUE_PATTERNS: dict[str, tuple[str, ...]] = {
    "支付问题": (
        "ödeme",
        "odeme",
        "payment",
        "pay",
        "card",
        "visa",
        "mastercard",
        "google pay",
        "binance",
        "usdt",
        "refund",
        "iade",
        "para",
        "checkout",
        "充值",
        "支付",
        "付款",
    ),
    "登录问题": (
        "login",
        "log in",
        "giriş",
        "giris",
        "hesap",
        "account",
        "şifre",
        "sifre",
        "password",
        "doğrulama",
        "dogrulama",
        "sign in",
        "登录",
        "账号",
        "密码",
        "验证",
    ),
    "设备卡顿": (
        "cihaz",
        "device",
        "phone",
        "açılmıyor",
        "acilmiyor",
        "kapanıyor",
        "kapaniyor",
        "donuyor",
        "kasıyor",
        "kasiyor",
        "lag",
        "fps",
        "siyah ekran",
        "freeze",
        "slow",
        "卡顿",
        "闪退",
        "黑屏",
        "打不开",
    ),
    "VPN 问题": (
        "vpn",
        "1.1.1.1",
        "ip",
        "bağlantı",
        "baglanti",
        "connection",
        "proxy",
        "tunnel",
        "连接",
        "代理",
    ),
    "封号问题": (
        "ban",
        "banned",
        "yasak",
        "hesap kapandı",
        "hesap kapandi",
        "account blocked",
        "封号",
        "封禁",
    ),
    "兑换码问题": (
        "redeem",
        "coupon",
        "code",
        "kod",
        "兑换码",
        "礼包码",
    ),
    "续费问题": (
        "süre",
        "sure",
        "bitiyor",
        "renewal",
        "renew",
        "gün",
        "gun",
        "saat",
        "续费",
        "到期",
        "时间",
    ),
    "退款问题": (
        "refund",
        "iade",
        "para iade",
        "chargeback",
        "退款",
        "退钱",
    ),
    "客服响应慢": (
        "yardım",
        "yardim",
        "destek",
        "support",
        "hala",
        "neden",
        "客服",
        "没人回",
        "还没处理",
    ),
    "游戏兼容问题": (
        "pubg",
        "free fire",
        "mobile legends",
        "roblox",
        "valorant",
        "oyun",
        "game",
        "兼容",
    ),
    "投诉情绪": (
        "dolandırıcı",
        "dolandirici",
        "scam",
        "berbat",
        "kötü",
        "kotu",
        "neden",
        "hala",
        "çalışmıyor",
        "calismiyor",
        "yardım",
        "yardim",
        "destek",
        "垃圾",
        "骗子",
        "投诉",
    ),
}


def classify_issue(text: str) -> list[str]:
    lowered = text.lower()
    return [
        issue
        for issue, patterns in ISSUE_PATTERNS.items()
        if any(pattern in lowered for pattern in patterns)
    ]


def issue_counts(messages: Iterable[Message]) -> Counter[str]:
    counter: Counter[str] = Counter()
    for message in messages:
        counter.update(classify_issue(message.content))
    return counter
