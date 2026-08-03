#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人力行政 AI 小助手 —— 邮件代发服务（本机 / 可托管）
==================================================
作用：浏览器无法直接发 SMTP 邮件（CORS + 凭证安全），所以由这个小服务代发。
      代发时只连接「请求里携带的」SMTP 服务器，不落盘、不经过任何第三方。

接口：POST /send-email
      请求体(JSON)：{ "to": "...", "subject": "...", "text": "...", "html": "...",
                       "from": "...", "fromName": "...", "pass": "...",
                       "host": "...", "port": 465, "ssl": true }
      响应(JSON)：{ "ok": true } 或 { "ok": false, "error": "..." }

默认监听：127.0.0.1:8787（仅本机，不对外暴露）
托管到服务器：设置环境变量 HR_RELAY_HOST=0.0.0.0 与 PORT=<平台端口>，
             并放在 https 反向代理之后（切勿用纯 http 公网裸奔，会被中间人窃听 SMTP 密码）。
             CORS 已放行 *，允许跨域（部署的网页）调用。

依赖：仅 Python 标准库（smtplib / email / http.server），无需 pip install。
关闭：直接关掉启动它的那个命令行窗口，或 Ctrl+C。

注意：
- QQ / 163 邮箱的「密码」要填「授权码」而非登录密码（在邮箱设置里开启 SMTP 后获取）。
- 公司 Exchange / 企业邮 端口与加密方式以 IT 部门为准（可选关掉 SSL 用 25/587 + STARTTLS）。
- 公开托管时该服务会代任何人发信（用的是调用方传来的 SMTP 凭据），请务必置于 https 之后、
  并仅对可信人群开放地址，避免被滥用于垃圾邮件中继。
"""

import http.server
import json
import os
import smtplib
import socketserver
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
from email.utils import formataddr

HOST = os.environ.get("HR_RELAY_HOST", "127.0.0.1")  # 本机默认；托管时设 0.0.0.0
PORT = int(os.environ.get("PORT", os.environ.get("HR_RELAY_PORT", "8787")))


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "HRMailRelay/1.0"

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        if self.path != "/send-email":
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
        except Exception as e:
            self._send_json(400, {"ok": False, "error": "请求解析失败：" + str(e)})
            return
        try:
            self.send_mail(data)
            self._send_json(200, {"ok": True})
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})

    @staticmethod
    def send_mail(d):
        to = (d.get("to") or "").strip()
        subject = (d.get("subject") or "").strip()
        text = d.get("text") or ""
        html = d.get("html") or ""
        from_addr = (d.get("from") or "").strip()
        from_name = (d.get("fromName") or "").strip()
        password = d.get("pass") or ""
        host = (d.get("host") or "smtp.qq.com").strip()
        port = int(d.get("port") or 465)
        use_ssl = bool(d.get("ssl", True))

        if not to or not from_addr:
            raise ValueError("收件人或发件人不能为空")

        msg = MIMEMultipart("alternative")
        msg["Subject"] = Header(subject, "utf-8").encode()
        msg["From"] = formataddr((from_name, from_addr)) if from_name else from_addr
        msg["To"] = to
        if text:
            msg.attach(MIMEText(text, "plain", "utf-8"))
        if html:
            msg.attach(MIMEText(html, "html", "utf-8"))

        recipients = [t.strip() for t in to.split(",") if t.strip()]
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=25) as s:
                s.ehlo()
                if password:
                    s.login(from_addr, password)
                s.sendmail(from_addr, recipients, msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=25) as s:
                s.ehlo()
                s.starttls()
                if password:
                    s.login(from_addr, password)
                s.sendmail(from_addr, recipients, msg.as_string())

    def _send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # 静默日志，避免刷屏


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((HOST, PORT), Handler) as httpd:
        scope = "本机(127.0.0.1)" if HOST in ("127.0.0.1", "localhost") else ("全部网卡(" + HOST + ") · 托管模式")
        print("✅ 人力行政 AI 小助手 · 邮件代发服务已启动")
        print("   监听：%s:%d/send-email" % (HOST, PORT))
        print("   范围：" + scope)
        if HOST not in ("127.0.0.1", "localhost"):
            print("   ⚠️ 托管模式：请确认已置于 https 反向代理之后，仅对可信人群开放。")
        else:
            print("   仅监听本机，关闭此窗口即可停止服务。")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止。")
