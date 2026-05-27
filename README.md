# Kindle Send 📚→📖

本地 EPUB 传书工具 — 双击启动，浏览器拖拽文件，QQ 邮箱 SMTP 直发到 Kindle。

## 特点

- **零依赖** — 纯 Python 标准库，无需 pip install
- **中文书名** — 完整支持中文 EPUB 文件名
- **IMAP 同步** — 发送后自动在 QQ 邮箱「已发送」留底
- **本地运行** — 文件不经过任何第三方服务器

## 使用

```bash
# 双击启动（macOS）
kindle_send.command

# 或命令行
python3 kindle_send.py
```

浏览器自动打开 → 展开 ⚙️ 设置 → 填入：
- Kindle 邮箱（xxx@kindle.com）
- QQ 邮箱 + SMTP 授权码

→ 拖拽 EPUB → 发送 → 1-5 分钟后 Kindle 同步

## 获取 QQ 邮箱授权码

QQ邮箱 → 设置 → 账户 → POP3/SMTP服务 → 开启 → 生成授权码（不是 QQ 密码）

## Amazon 设置

Amazon 官网 → 管理我的内容和设备 → 首选项 → 个人文档设置 → 将 QQ 邮箱添加为「已批准的发件人」

## 架构

```
浏览器拖拽 EPUB → 本地 HTTP 服务器 → SMTP 发送 → Amazon → Kindle
                                    ↘ IMAP → QQ邮箱已发送
```
