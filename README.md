# CT8 保活脚本

通过 GitHub Actions 定时模拟登录 [panel.ct8.pub](https://panel.ct8.pub) 面板，防止账号因长期不活跃被回收。支持**多账号**、**Telegram 推送**登录结果，并会**自动保活仓库本身**（防止 GitHub 因仓库不活跃停用定时任务）。

## 目录结构

```
ct8-keepalive/
├── .github/workflows/ct8-keepalive.yml   # GitHub Actions 定时任务
├── keepalive.py                          # 主脚本
└── requirements.txt
```

## 使用步骤

### 1. 新建一个 GitHub 仓库（建议设为 Private）

把 `keepalive.py`、`.github/workflows/ct8-keepalive.yml`、`requirements.txt` 三个文件按原目录结构上传上去。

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
  {"username": "你的CT8用户名1", "password": "密码1", "remark": "主账号"},
  {"username": "你的CT8用户名2", "password": "密码2", "remark": "小号"}
]
```

> 注意：把整段 JSON（包括中括号）原样粘贴进 Secret 的值里，不要额外加引号。

### 3. 触发方式

- **自动**：默认每月 1 日北京时间 11:00 跑一次（workflow 里的 cron 是 UTC 时间 `0 3 1 * *`）。
- **手动测试**：进入仓库 **Actions** 标签 → 选择 `CT8 Keepalive` → **Run workflow**，可以立即跑一次验证配置是否正确。

### 4. 调整频率

如果想更稳妥（比如每周保活一次），编辑 `.github/workflows/ct8-keepalive.yml` 里的 cron：

```yaml
- cron: '0 3 * * 1'   # 每周一 UTC 03:00 = 北京时间 11:00
```

## 仓库自动保活（解决 GitHub 停用定时任务的问题）

GitHub 的规则：一个仓库如果 **60 天内没有任何提交**，它的 scheduled workflow 会被自动停用（需要手动进 Actions 页面重新启用）。

为此，workflow 里加了一步 `Keep repo alive (auto commit)`：

- 每次运行（无论 CT8 登录成功与否，`if: always()`）都会往仓库写入/更新 `.keepalive/last_run.txt`（记录最近一次运行时间），然后自动 `git commit` + `git push`。
- 这样只要 workflow 按计划触发一次，仓库就有了一次新提交，GitHub 不会因为"不活跃"而关闭定时任务。
- 不需要额外配置：workflow 默认的 `GITHUB_TOKEN` 已经有权限做这个提交（workflow 文件里已经把 `permissions.contents` 设为 `write`）。

> 如果仓库是 **Fork** 出来的，默认 `GITHUB_TOKEN` 的写权限可能受限，建议直接新建一个独立仓库（不要 Fork），或在仓库 **Settings → Actions → General → Workflow permissions** 里手动勾选 "Read and write permissions"。

如果你希望完全不产生额外提交记录，只想手动记得偶尔点一下 **Actions → Run workflow**，可以把这一步从 workflow 里删掉即可。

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
