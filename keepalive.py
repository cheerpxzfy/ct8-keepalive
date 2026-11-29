#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CT8 (panel.ct8.pub) 保活脚本
- 使用 Playwright 模拟浏览器登录面板，触发"最近登录时间"更新，防止账号被回收
- 支持多账号（通过环境变量 ACCOUNTS 传入 JSON 数组）
- 登录结果通过 Telegram Bot 推送

环境变量：
  ACCOUNTS         必填。JSON 数组字符串，例如：
                    [{"username":"abc123","password":"pass1","remark":"账号1"},
                     {"username":"def456","password":"pass2","remark":"账号2"}]
  TG_BOT_TOKEN     可选。Telegram Bot Token，不填则不推送
  TG_CHAT_ID       可选。Telegram Chat ID，不填则不推送
  LOGIN_URL        可选。默认 https://panel.ct8.pub/login
  HEADLESS         可选。默认 true
"""

import os
import sys
import json
import time
import traceback
from datetime import datetime, timezone, timedelta

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

LOGIN_URL = os.environ.get("LOGIN_URL", "https://panel.ct8.pub/login")
HEADLESS = os.environ.get("HEADLESS", "true").lower() != "false"

TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "").strip()

BEIJING_TZ = timezone(timedelta(hours=8))


def now_str():
    return datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")


def load_accounts():
    raw = os.environ.get("ACCOUNTS", "").strip()
    if not raw:
        print("[错误] 未设置 ACCOUNTS 环境变量", file=sys.stderr)
        sys.exit(1)
    try:
        accounts = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"[错误] ACCOUNTS 不是合法 JSON: {e}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(accounts, list) or not accounts:
        print("[错误] ACCOUNTS 必须是非空数组", file=sys.stderr)
        sys.exit(1)
    for i, acc in enumerate(accounts):
        if "username" not in acc or "password" not in acc:
            print(f"[错误] 第 {i+1} 个账号缺少 username/password", file=sys.stderr)
            sys.exit(1)
    return accounts


def login_one(playwright, username: str, password: str, remark: str = ""):
    """
    登录单个 CT8 账号，返回 (success: bool, message: str)
    """
    label = remark or username
    browser = None
    try:
        browser = playwright.chromium.launch(headless=HEADLESS)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.set_default_timeout(45000)

        page.goto(LOGIN_URL, wait_until="domcontentloaded")

        # 尝试定位用户名/密码输入框（不同面板版本字段名可能略有差异，做多重兜底）
        username_selectors = [
            "input[name='username']",
            "input#username",
            "input[type='text']",
        ]
        password_selectors = [
            "input[name='password']",
            "input#password",
            "input[type='password']",
        ]

        username_input = None
        for sel in username_selectors:
            try:
                page.wait_for_selector(sel, timeout=5000)
                username_input = page.locator(sel).first
                break
            except PlaywrightTimeoutError:
                continue

        password_input = None
        for sel in password_selectors:
            try:
                page.wait_for_selector(sel, timeout=5000)
                password_input = page.locator(sel).first
                break
            except PlaywrightTimeoutError:
                continue

        if username_input is None or password_input is None:
            return False, f"{label}: 未找到登录表单输入框，页面结构可能已变化"

        username_input.fill(username)
        password_input.fill(password)

        # 提交表单：优先找提交按钮，找不到就按回车
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Login')",
            "button:has-text('登录')",
            "button:has-text('Sign in')",
        ]
        clicked = False
        for sel in submit_selectors:
            try:
                btn = page.locator(sel).first
                if btn.count() > 0:
                    btn.click(timeout=5000)
                    clicked = True
                    break
            except Exception:
                continue
        if not clicked:
            password_input.press("Enter")

        # 等待跳转或页面变化，判断是否登录成功
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except PlaywrightTimeoutError:
            pass

        time.sleep(2)

        current_url = page.url
        page_content = page.content()

        # 常见失败特征
        fail_markers = ["incorrect", "invalid", "错误", "失败", "Invalid credentials"]
        login_failed = any(m.lower() in page_content.lower() for m in fail_markers if m)

        # 常见成功特征：跳出 /login 路径，或出现面板关键字
        success_hint = ("/login" not in current_url) or any(
            kw in page_content for kw in ["Logout", "退出", "Dashboard", "控制面板"]
        )

        context.close()
        browser.close()

        if login_failed and not success_hint:
            return False, f"{label}: 登录失败（用户名或密码可能有误）"
        if success_hint:
            return True, f"{label}: 登录成功 ✅"
        return False, f"{label}: 登录状态未知，请人工确认（最终URL: {current_url}）"

    except Exception as e:
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        return False, f"{label}: 登录异常 - {e}"


def send_telegram(text: str):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("[提示] 未配置 TG_BOT_TOKEN / TG_CHAT_ID，跳过 Telegram 推送")
        return
    import urllib.request
    import urllib.parse

    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        print("[提示] Telegram 推送成功")
    except Exception as e:
        print(f"[警告] Telegram 推送失败: {e}", file=sys.stderr)


def main():
    accounts = load_accounts()
    results = []

    with sync_playwright() as p:
        for acc in accounts:
            username = acc["username"]
            password = acc["password"]
            remark = acc.get("remark", "")
            ok, msg = login_one(p, username, password, remark)
            results.append((ok, msg))
            print(msg)
            time.sleep(3)  # 避免请求过于密集

    success_count = sum(1 for ok, _ in results if ok)
    total = len(results)

    lines = [
        "<b>CT8 保活任务完成</b>",
        f"时间：{now_str()} (UTC+8)",
        f"结果：{success_count}/{total} 个账号成功",
        "",
    ]
    for ok, msg in results:
        icon = "✅" if ok else "❌"
        lines.append(f"{icon} {msg}")

    report = "\n".join(lines)
    print("\n" + "=" * 40)
    print(report)
    send_telegram(report)

    # 有任意账号失败则以非零退出码结束，方便在 Actions 中看到红色告警
    if success_count < total:
        sys.exit(1)


if __name__ == "__main__":
    main()
