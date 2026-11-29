# CT8 保活脚本

通过 GitHub Actions 定时登录 [panel.ct8.pl](https://panel.ct8.pl) 面板，防止账号因长期不活跃被回收。支持**多账号**、**Telegram 推送**登录结果，并会**自动保活仓库本身**（防止 GitHub 因仓库不活跃停用定时任务）。

## 目录结构

```
ct8-keepalive/
├── .github/workflows/ct8-keepalive.yml   # GitHub Actions 定时任务
└── keepalive.py                          # 主脚本（仅用标准库，无需 requirements.txt）
```

## 使用步骤

### 1. 新建一个 GitHub 仓库

把 `keepalive.py` 和 `.github/workflows/ct8-keepalive.yml` 按原目录结构上传上去。

### 2. 配置 Secrets

进入仓库 **Settings → Secrets and variables → Actions → New repository secret**，添加：

| Secret 名 | 说明 | 示例 |
|---|---|---|
| `ACCOUNTS` | **必填**。JSON 数组，一个账号一个对象 | 见下方示例 |
| `TG_BOT_TOKEN` | 选填。Telegram Bot Token（找 [@BotFather](https://t.me/BotFather) 创建） | `123456:ABC-DEF...` |
| `TG_CHAT_ID` | 选填。接收消息的 Chat ID（找 [@userinfobot](https://t.me/userinfobot) 获取自己的） | `123456789` |

`ACCOUNTS` 示例（多账号用数组追加即可，`remark` 可省略）：

```json
[
  {"username": "你的CT8面板用户名1", "password": "密码1", "remark": "主账号"},
  {"username": "你的CT8面板用户名2", "password": "密码2", "remark": "小号"}
]
```

> 注意两点：
> 1. 填的是**面板登录密码**，不是 SSH 密码，两者不一样。
> 2. 把整段 JSON（包括中括号）原样粘贴进 Secret 的值里，不要额外加引号。

### 3. 触发方式

- **自动**：默认每周一北京时间 11:00 跑一次（workflow 里的 cron 是 UTC 时间 `0 3 * * 1`）。CT8 的账号不活跃停用窗口通常远大于 7 天，每周一次足够安全。
- **手动测试**：进入仓库 **Actions** 标签 → 选择 `CT8 Keepalive` → **Run workflow**，可以立即跑一次验证配置是否正确。

## Telegram 推送效果

每次运行结束会推送一条汇总消息，包含每个账号的成功/失败状态，例如：

```
CT8 保活任务完成
时间：2026-11-29 11:05:00 (UTC+8)
结果：2/2 个账号成功

✅ 主账号: 登录成功 ✅
✅ 小号: 登录成功 ✅
```

任意账号登录失败时，脚本会以非零状态退出，Actions 页面会显示红色失败标记，方便你一眼看到问题。
