#!/usr/bin/env python3
"""
Kindle Send — 本地 EPUB 传书工具
双击运行 → 浏览器打开 → 拖拽文件 → 发送到 Kindle
纯 Python 标准库，零依赖
"""
import http.server
import imaplib
import json
import os
import smtplib
import sys
import time
import threading
import webbrowser
import cgi
import io
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path

CONFIG_FILE = os.path.expanduser("~/.kindle_send_config.json")
PORT = 18090
HOST = "127.0.0.1"

DEFAULT_CONFIG = {
    "kindle_email": "",
    "sender_email": "",
    "sender_pass": "",
    "smtp_host": "smtp.qq.com",
    "smtp_port": 465,
}


def load_config():
    try:
        with open(CONFIG_FILE) as f:
            return json.load(f)
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Kindle Send · EPUB 传书</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: #f5f5f5; color: #333; min-height: 100vh;
  display: flex; justify-content: center; align-items: center;
}
.container { width: 100%; max-width: 480px; padding: 20px; }
h1 { text-align: center; font-size: 28px; color: #2c3e50; margin-bottom: 4px; }
.subtitle { text-align: center; color: #888; font-size: 13px; margin-bottom: 24px; }

.card {
  background: #fff; border-radius: 12px; padding: 24px;
  box-shadow: 0 2px 12px rgba(0,0,0,0.06); margin-bottom: 16px;
}

/* 拖拽区 */
.drop-zone {
  border: 3px dashed #d0d0d0; border-radius: 12px; padding: 48px 24px;
  text-align: center; cursor: pointer; transition: all 0.2s;
  background: #fafafa;
}
.drop-zone:hover, .drop-zone.dragover {
  border-color: #2c3e50; background: #f0f4f8;
}
.drop-icon { font-size: 48px; display: block; margin-bottom: 8px; }
.drop-title { font-size: 16px; color: #555; }
.drop-hint { font-size: 12px; color: #aaa; margin-top: 4px; }

/* 文件信息 */
.file-info { display: none; text-align: center; padding: 16px 0; }
.file-info.show { display: block; }
.file-icon { font-size: 36px; }
.file-name { font-size: 15px; color: #333; margin-top: 4px; word-break: break-all; }
.file-size { font-size: 12px; color: #999; }

/* 按钮 */
.btn {
  display: block; width: 100%; padding: 14px; font-size: 16px;
  border: none; border-radius: 8px; cursor: pointer; font-weight: bold;
  transition: all 0.2s;
}
.btn-send {
  background: #2c3e50; color: #fff; margin-top: 12px;
}
.btn-send:hover { background: #1a252f; }
.btn-send:disabled { background: #ccc; cursor: not-allowed; }
.btn-send.loading { opacity: 0.8; }
.btn-clear {
  background: #eee; color: #666; margin-top: 8px; font-size: 13px;
}
.btn-clear:hover { background: #ddd; }

/* 设置区 */
.settings-toggle {
  text-align: center; color: #2c3e50; font-size: 13px;
  cursor: pointer; margin-top: 16px;
}
.settings-panel { display: none; margin-top: 12px; }
.settings-panel.show { display: block; }

label {
  display: block; font-size: 13px; color: #555; margin-top: 12px; margin-bottom: 4px;
}
input[type="text"], input[type="password"] {
  width: 100%; padding: 10px 12px; border: 1px solid #d0d0d0;
  border-radius: 6px; font-size: 14px; background: #fafafa;
}
input:focus { outline: none; border-color: #2c3e50; background: #fff; }
.save-btn {
  width: 100%; padding: 10px; margin-top: 16px;
  background: #27ae60; color: #fff; border: none; border-radius: 6px;
  font-size: 15px; cursor: pointer; font-weight: bold;
}
.save-btn:hover { background: #219a52; }

/* 状态 */
.status {
  text-align: center; font-size: 14px; margin-top: 12px; min-height: 20px;
}
.status.success { color: #27ae60; }
.status.error { color: #e74c3c; }
.status.info { color: #666; }

.progress-bar {
  height: 4px; background: #e0e0e0; border-radius: 2px; margin-top: 8px; overflow: hidden;
}
.progress-fill {
  height: 100%; background: #2c3e50; border-radius: 2px; width: 0%;
  transition: width 0.3s;
}

.tips { font-size: 12px; color: #aaa; line-height: 1.8; margin-top: 8px; }
.tips .warn { color: #e67e22; }

.hidden { display: none !important; }
</style>
</head>
<body>
<div class="container">
  <h1>📚 EPUB → Kindle</h1>
  <p class="subtitle">通过 QQ 邮箱 SMTP 发送，本地不留痕</p>

  <div class="card">
    <!-- 拖拽区 -->
    <div class="drop-zone" id="dropZone">
      <span class="drop-icon">⬆️</span>
      <span class="drop-title">拖拽 EPUB 文件到此处</span>
      <span class="drop-hint">或点击选择 · 最大 50MB</span>
    </div>

    <!-- 文件信息 -->
    <div class="file-info" id="fileInfo">
      <span class="file-icon">📖</span>
      <div class="file-name" id="fileName"></div>
      <div class="file-size" id="fileSize"></div>
    </div>

    <!-- 按钮 -->
    <button class="btn btn-send" id="sendBtn" disabled>🚀 发送到 Kindle</button>
    <button class="btn btn-clear hidden" id="clearBtn">清除文件</button>

    <!-- 进度 -->
    <div class="progress-bar hidden" id="progressBar">
      <div class="progress-fill" id="progressFill"></div>
    </div>
    <div class="status" id="status"></div>
  </div>

  <!-- 设置 -->
  <div class="settings-toggle" id="settingsToggle">⚙️ 邮箱设置 ▾</div>
  <div class="card settings-panel" id="settingsPanel">
    <label for="kindleEmail">📧 Kindle 邮箱</label>
    <input type="text" id="kindleEmail" placeholder="xxx@kindle.com">

    <label for="senderEmail">📤 QQ 邮箱地址</label>
    <input type="text" id="senderEmail" placeholder="yourname@qq.com">

    <label for="senderPass">🔑 SMTP 授权码 <span style="color:#aaa;font-weight:normal;">(非 QQ 密码)</span></label>
    <input type="password" id="senderPass" placeholder="16位授权码">

    <div class="tips">
      📌 如何获取授权码：QQ邮箱 → 设置 → 账户 → POP3/SMTP服务 → 开启 → 生成授权码<br>
      <span class="warn">⚠️ 发件邮箱需在 Amazon 官网设为「已批准的发件人」</span>
    </div>

    <button class="save-btn" id="saveBtn">💾 保存设置</button>
    <button class="btn btn-send" id="testBtn" style="margin-top:8px;background:#3498db;">🔍 测试 SMTP 连接</button>
  </div>
</div>

<script>
const $ = id => document.getElementById(id);
const dropZone = $('dropZone');
const fileInfo = $('fileInfo');
const sendBtn = $('sendBtn');
const clearBtn = $('clearBtn');
const testBtn = $('testBtn');
const progressBar = $('progressBar');
const progressFill = $('progressFill');
const statusEl = $('status');
const settingsToggle = $('settingsToggle');
const settingsPanel = $('settingsPanel');

let selectedFile = null;

// ===== 设置面板 =====
settingsToggle.addEventListener('click', () => {
  settingsPanel.classList.toggle('show');
  settingsToggle.textContent = settingsPanel.classList.contains('show')
    ? '⚙️ 邮箱设置 ▴' : '⚙️ 邮箱设置 ▾';
});

// 加载设置
async function loadConfig() {
  try {
    const resp = await fetch('/api/config');
    const cfg = await resp.json();
    $('kindleEmail').value = cfg.kindle_email || '';
    $('senderEmail').value = cfg.sender_email || '';
    $('senderPass').value = cfg.sender_pass || '';
    // 服务器连接正常
  } catch(e) {
    showStatus('⚠️ 无法连接服务器。请先双击 kindle_send.command 启动', 'error');
  }
}
loadConfig();

// 保存设置
$('saveBtn').addEventListener('click', async () => {
  const cfg = {
    kindle_email: $('kindleEmail').value.trim(),
    sender_email: $('senderEmail').value.trim(),
    sender_pass: $('senderPass').value.trim(),
  };
  const resp = await fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(cfg)
  });
  if (resp.ok) {
    showStatus('设置已保存 ✅', 'success');
  }
});

// ===== 拖拽 =====
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  const files = e.dataTransfer.files;
  if (files.length > 0) handleFile(files[0]);
});
dropZone.addEventListener('click', () => {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.epub';
  input.onchange = () => { if (input.files.length > 0) handleFile(input.files[0]); };
  input.click();
});

function handleFile(file) {
  if (!file.name.toLowerCase().endsWith('.epub')) {
    showStatus('请选择 EPUB 文件', 'error'); return;
  }
  if (file.size > 50 * 1024 * 1024) {
    showStatus('文件不能超过 50MB', 'error'); return;
  }
  selectedFile = file;
  $('fileName').textContent = file.name;
  $('fileSize').textContent = formatSize(file.size);
  fileInfo.classList.add('show');
  dropZone.style.display = 'none';
  sendBtn.disabled = false;
  clearBtn.classList.remove('hidden');
  statusEl.textContent = '';
}

$('clearBtn').addEventListener('click', () => {
  selectedFile = null;
  fileInfo.classList.remove('show');
  dropZone.style.display = '';
  sendBtn.disabled = true;
  clearBtn.classList.add('hidden');
  statusEl.textContent = '';
  progressBar.classList.add('hidden');
});

function formatSize(b) {
  if (b < 1024) return b + ' B';
  if (b < 1024*1024) return (b/1024).toFixed(1) + ' KB';
  return (b/1024/1024).toFixed(1) + ' MB';
}

// ===== 发送 =====
sendBtn.addEventListener('click', async () => {
  if (!selectedFile) {
    showStatus('请先选择 EPUB 文件', 'error');
    return;
  }

  // 检查服务器连接
  let cfg;
  try {
    cfg = await (await fetch('/api/config')).json();
  } catch(e) {
    showStatus('❌ 无法连接服务器，请确认已双击启动 kindle_send.command', 'error');
    return;
  }

  if (!cfg.kindle_email || !cfg.sender_email || !cfg.sender_pass) {
    settingsPanel.classList.add('show');
    settingsToggle.textContent = '⚙️ 邮箱设置 ▴';
    showStatus('请先展开设置，填写邮箱信息', 'error');
    return;
  }

  sendBtn.disabled = true;
  sendBtn.textContent = '⏳ 发送中...';
  sendBtn.classList.add('loading');
  progressBar.classList.remove('hidden');
  progressFill.style.width = '0%';
  statusEl.textContent = '';
  statusEl.className = 'status';

  const formData = new FormData();
  formData.append('file', selectedFile);

  try {
    const resp = await fetch('/api/send', { method: 'POST', body: formData });
    const result = await resp.json();
    
    if (result.success) {
      progressFill.style.width = '100%';
      showStatus('✅ 发送成功！等待 Kindle 同步（1-5 分钟）', 'success');
    } else {
      progressFill.style.width = '0%';
      progressBar.classList.add('hidden');
      showStatus('❌ ' + result.error, 'error');
    }
  } catch(e) {
    progressFill.style.width = '0%';
    progressBar.classList.add('hidden');
    showStatus('❌ 发送失败，请检查网络并确认服务器在运行', 'error');
  }

  sendBtn.textContent = '🚀 发送到 Kindle';
  sendBtn.classList.remove('loading');
  setTimeout(() => { sendBtn.disabled = false; }, 800);
});

// 测试 SMTP
$('testBtn').addEventListener('click', async () => {
  testBtn.disabled = true;
  testBtn.textContent = '⏳ 测试中...';
  statusEl.textContent = '';
  statusEl.className = 'status';
  try {
    const resp = await fetch('/api/test', { method: 'POST' });
    const result = await resp.json();
    if (result.success) {
      showStatus('✅ SMTP 连接成功！测试邮件已发到你的 QQ 邮箱', 'success');
    } else {
      showStatus('❌ ' + result.error, 'error');
    }
  } catch(e) {
    showStatus('❌ 服务器连接失败', 'error');
  }
  testBtn.textContent = '🔍 测试 SMTP 连接';
  testBtn.disabled = false;
});

function showStatus(msg, cls) {
  statusEl.textContent = msg;
  statusEl.className = 'status ' + cls;
}
</script>
</body>
</html>"""


class KindleHandler(http.server.BaseHTTPRequestHandler):
    """HTTP request handler with CORS and API endpoints."""

    def do_GET(self):
        if self.path == "/":
            self._serve_html()
        elif self.path == "/api/config":
            self._serve_json(200, load_config())
        else:
            self._serve_html()

    def do_POST(self):
        if self.path == "/api/config":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            cfg = json.loads(body)
            save_config({**DEFAULT_CONFIG, **cfg})
            self._serve_json(200, {"ok": True})

        elif self.path == "/api/send":
            cfg = load_config()
            if not cfg.get("kindle_email") or not cfg.get("sender_email") or not cfg.get("sender_pass"):
                self._serve_json(400, {"success": False, "error": "邮箱未配置"})
                return

            result = self._send_email(cfg, is_test=False)
            self._serve_json(200 if result["success"] else 400, result)

        elif self.path == "/api/test":
            # SMTP 连通性测试：发一封测试邮件到自己邮箱
            cfg = load_config()
            if not cfg.get("sender_email") or not cfg.get("sender_pass"):
                self._serve_json(400, {"success": False, "error": "请先填写发件邮箱和授权码"})
                return
            result = self._send_email(cfg, is_test=True)
            self._serve_json(200 if result["success"] else 400, result)
        else:
            self._serve_json(404, {"error": "not found"})

    def _send_email(self, cfg, is_test=False):
        """发送邮件。is_test=True 时发测试邮件到自己邮箱。"""
        try:
            msg = MIMEMultipart()
            msg.set_charset("utf-8")
            msg["From"] = cfg["sender_email"]

            if is_test:
                msg["To"] = cfg["sender_email"]
                msg["Subject"] = "Kindle Send 测试邮件"
                from email.mime.text import MIMEText
                body = MIMEText("如果你收到这封邮件，说明 SMTP 配置正确！\n\n可以正常发送 EPUB 到 Kindle 了。", "plain", "utf-8")
                msg.attach(body)
            else:
                msg["To"] = cfg["kindle_email"]
                # 解析上传的文件
                content_type = self.headers.get("Content-Type", "")
                form = cgi.FieldStorage(
                    fp=self.rfile,
                    headers=self.headers,
                    environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": content_type},
                )
                file_item = form["file"]
                filename = file_item.filename
                file_data = file_item.file.read()

                if not filename.lower().endswith(".epub"):
                    return {"success": False, "error": "仅支持 EPUB"}

                import re
                from email.header import Header
                # 保留中文、字母、数字、空格和常见符号
                subject = re.sub(r'[<>:"/\\|?*]', '', os.path.splitext(filename)[0]).strip()
                if not subject:
                    subject = "Book"
                msg["Subject"] = Header(subject, "utf-8")

                # 附件名：中文用 ASCII 回退，Amazon 根据邮件主题命名
                safe_name = filename
                try:
                    filename.encode('ascii')
                except UnicodeEncodeError:
                    safe_name = "book.epub"
                part = MIMEBase("application", "octet-stream")
                part.set_payload(file_data)
                encoders.encode_base64(part)
                part.add_header("Content-Disposition", "attachment", filename=safe_name)
                msg.attach(part)
                
                # 整体消息 UTF-8
                del msg["Content-Type"]
                msg["Content-Type"] = 'multipart/mixed; charset="utf-8"'

            # SMTP 发送
            host = cfg.get("smtp_host", "smtp.qq.com")
            port = int(cfg.get("smtp_port", 465))

            sys.stderr.write(f"[SMTP] 连接 {host}:{port}...\n")
            if port == 465:
                server = smtplib.SMTP_SSL(host, port, timeout=30)
            else:
                server = smtplib.SMTP(host, port, timeout=30)
                server.starttls()

            sys.stderr.write(f"[SMTP] 登录 {cfg['sender_email']}...\n")
            server.login(cfg["sender_email"], cfg["sender_pass"])

            sys.stderr.write(f"[SMTP] 发送到 {msg['To']}...\n")
            server.sendmail(cfg["sender_email"], msg["To"], msg.as_string())
            server.quit()
            sys.stderr.write(f"[SMTP] ✅ 发送成功\n")

            # 同步到 QQ 邮箱「已发送」
            try:
                sys.stderr.write(f"[IMAP] 连接 imap.qq.com...\n")
                imap = imaplib.IMAP4_SSL("imap.qq.com", 993, timeout=15)
                imap.login(cfg["sender_email"], cfg["sender_pass"])
                imap.append('"Sent"', "\\Seen", imaplib.Time2Internaldate(time.time()), msg.as_string().encode("utf-8"))
                imap.logout()
                sys.stderr.write(f"[IMAP] ✅ 已同步到 QQ 已发送\n")
            except Exception as e:
                sys.stderr.write(f"[IMAP] ⚠️ 同步失败（不影响发送）: {e}\n")

            return {"success": True}
        except smtplib.SMTPAuthenticationError:
            sys.stderr.write(f"[SMTP] ❌ 授权码错误\n")
            return {"success": False, "error": "授权码错误，请在设置中重新填写"}
        except smtplib.SMTPConnectError:
            sys.stderr.write(f"[SMTP] ❌ 无法连接服务器\n")
            return {"success": False, "error": "无法连接邮件服务器，请检查网络"}
        except Exception as e:
            sys.stderr.write(f"[SMTP] ❌ {e}\n")
            return {"success": False, "error": str(e)[:200]}

    def _serve_html(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def _serve_json(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def log_message(self, format, *args):
        """输出访问日志以便调试"""
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), format % args))


def main():
    # Ensure config exists
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)

    server = http.server.HTTPServer((HOST, PORT), KindleHandler)
    url = f"http://{HOST}:{PORT}"

    print(f"\n  📚 Kindle Send 已启动\n")
    print(f"  👉 浏览器打开 {url}\n")
    print(f"  拖拽 EPUB → 发送 → 完成")
    print(f"  关闭此窗口可停止服务\n")

    # Open browser after a short delay
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  已关闭")
        server.server_close()


if __name__ == "__main__":
    main()
