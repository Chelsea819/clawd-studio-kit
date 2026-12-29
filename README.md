# Clawd Studio Kit (macOS & Linux)

一套专为 **多开 AI 编程会话（Antigravity + Codex）** 打造的轻量本地效率套件，零外部 Python 依赖、纯本地 SQLite 存储、无云端隐私泄露。

## 核心功能

1. **多 AI 会话实时监控（Antigravity + Codex）**
   - 通过全局 Hook 自动感知所有并发会话的 `运行中 / 后台中 / 回复完成 / 出错` 状态（带 5 秒写盘节流，不伤 SSD）。
   - Antigravity 调用 `ask_question` 时，Web 面板显示「待回复」，终端看板显示 `REPLY`。回答后恢复运行，清理已完成会话会保留待回复项。升级时重新运行安装脚本并重启面板，以注册新 Hook。
   - Web 面板优先显示待回复和最近两分钟结束的会话。在最近 50 条之外，还会保留运行中、后台等待、待回复和刚结束的会话。
   - 如果丢失结束事件，面板会在 5 秒后尝试只读查询 Codex 的回合索引或 Antigravity 的会话摘要。仅在有匹配的结束记录时更新缓存。超过两分钟的补记不会新增未读。运行 `python3 ~/.gemini/config/scripts/session-tracker.py --sync` 还可校正旧版本将关闭时间记为完成时间的 Codex 记录。
   - 刚跑完的会话自动标 **`✦ 未读`**，点击卡片可切回对应项目窗口并消掉未读。
   - 单轮正常结束且用时至少 **20 秒** 时发送桌面通知。macOS 上若检测到 Clawd Float 正在运行，则保留未读状态并省去重复的完成通知。任务出错仍会通知。
2. **Clawd Studio 暖白悬浮面板 (`agy-hud`)**
   - 双 Tab 一体：`会话`（并发监控） + `待办`（每日任务、P0/P1/P2、截止时间、每日固定任务 `🔁`、未完成次日自动顺延）。
   - **每天 10:40** 还没写今日计划自动提醒；临期/超时卡片高亮催办；内置 **25 分钟番茄钟**。
3. **零额外空间占用的 AI 自动日报（每天 20:00）**
   - 本地 SQLite 仅保存会话索引指针（不复制聊天原文）。
   - 每天 **20:00**（macOS `launchd` / Linux `systemd`）自动用 `codex exec --ephemeral` 按当天时间戳提取 Antigravity + Codex 会话，生成结构化 Markdown + 可视化 HTML 复盘（含产出指标、`If-Then` 踩坑方法论、跨工作互联图谱、反直觉洞察、顿悟追问与认知增量）；若当天已提前手动生成，20:00 自动跳过不重复跑。
   - 面板一键 **`🎨 AGY 润色+检索`**：调用 Antigravity (`Neon Medium`) 润色语言、重设计页面，并联网检索 2～4 篇相关论文/GitHub 开源项目做成「外部参考与前沿 Radar」。
4. **可搭配桌面宠物 Clawd on Desk**
   - Mac 版官方安装包：前往 [Clawd on Desk Releases](https://github.com/rullerzhou-afk/clawd-on-desk/releases/latest) 下载 `arm64.dmg`（M 系列）或 `x64.dmg`（Intel），安装后在 Settings 中启用 Antigravity / Codex 即可与面板联动。

---

## 快速安装（Mac / Linux 通用）

```bash
chmod +x install.sh uninstall.sh
./install.sh
```

> 默认日报存放在 `~/clawd-daily/`，安装时可自定义：
> ```bash
> CLAWD_DAILY_DIR="$HOME/Documents/daily" ./install.sh
> ```
> 安装后也可随时修改 `~/.config/clawd-studio/config.json`。
>
> **Ubuntu / Linux 双面板模式（Web / 暖白 GTK 桌面悬浮窗）**：
> - 默认使用跨平台 **Web 模式**（`http://127.0.0.1:23338`）；如需原生置顶 **暖白 GTK 悬浮窗**，安装时可指定：
>   ```bash
>   CLAWD_HUD_MODE=gtk ./install.sh
>   ```
> - 后续 `git pull && ./install.sh` 升级会自动保留已选模式；平时也可用 `agy-start --gtk` / `agy-start --web` 随时切换（若系统未装 GTK3/Cairo 绑定则自动回退 Web 模式）。

---

## 面板中的日报和清理操作

1. 点「Codex 总结今日」生成日报。面板显示运行状态，任务结束后会提示是否生成了新的 HTML。
2. 有了今天的 HTML 后，可以点「AGY 润色+检索」。如果本机没有配置语言服务地址或连接被拒绝，脚本会尝试调用已安装的 `agy` 命令行工具。面板会区分已派发和文件已更新。
3. 点「可视化日报」打开已有的 HTML。当天还没有日报时，面板会提示先生成，不会自动调用模型。

「清理已完成」只处理当前标签页。会话页只移除状态为 `DONE` 的面板记录，保留原始对话和其他状态的会话。待办页保留每日固定任务。

## 常用命令

```bash
# 一键启动 / 关闭整套桌面面板与桌宠
agy-start            # 启动桌宠 + Clawd Studio 面板
agy-stop             # 临时关闭窗口
agy-stop --all       # 停用窗口 + 20:00 定时任务
agy-start --all      # 恢复整套服务

# 终端实时看板
agy-board -w

# 每日待办 CLI
todo add "完成核心模块联调 18:00 P0"
todo add "每日进度梳理与复盘 10:30" --daily
todo ls
todo done 1
todo open            # 打开今日 Markdown 日报

# 手动触发日报总结 / Antigravity 润色与论文检索
clawd-daily-recap --open
clawd-daily-recap --polish-only --open
```

## 卸载

```bash
./uninstall.sh
```
卸载仅移除脚本与定时任务，**不会删除**你的待办数据库（`~/.local/share/clawd-daily/tasks.db`）和已生成的日报文件。

## 可选扩展

[本地待办收件箱](inbox/README.md) 支持审阅候选、跟进事项和按完成时间回顾。可选接入飞书文字与图片或导入历史候选。默认安装不启用扩展，也不会自动创建待办。
