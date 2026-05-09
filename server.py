#!/usr/bin/env python3
import sys
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError

LM_HOST = 'localhost'
LM_PORT = 1234
SERVER_PORT = 8080

class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ('/', '/chat.html'):
            self.serve_html()
        elif self.path.startswith('/v1/'):
            self.proxy_request('GET')
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path.startswith('/v1/'):
            self.proxy_request('POST')
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_cors_headers()
        self.end_headers()

    def serve_html(self):
        html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chat.html')
        try:
            with open(html_path, 'r', encoding='utf-8') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))
        except FileNotFoundError:
            self.send_error(404, 'chat.html not found')

    def proxy_request(self, method):
        lm_url = f'http://{LM_HOST}:{LM_PORT}{self.path}'
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else None
        headers = {}
        for key in ('Content-Type', 'Authorization', 'Accept'):
            if key in self.headers:
                headers[key] = self.headers[key]
        try:
            req = Request(lm_url, data=body, headers=headers, method=method)
            is_stream = 'Accept' in headers and 'event-stream' in headers.get('Accept', '')
            if is_stream:
                self.proxy_stream(req)
            else:
                self.proxy_simple(req)
        except HTTPError as e:
            self.send_response(e.code)
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(e.read())
        except Exception as e:
            self.send_response(502)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(str(e).encode('utf-8'))

    def proxy_simple(self, req):
        with urlopen(req) as resp:
            self.send_response(resp.status)
            for key, val in resp.getheaders():
                if key.lower() not in ('transfer-encoding', 'connection'):
                    self.send_header(key, val)
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(resp.read())

    def proxy_stream(self, req):
        with urlopen(req) as resp:
            self.send_response(resp.status)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.send_cors_headers()
            self.end_headers()
            try:
                while True:
                    chunk = resp.read(512)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except Exception:
                pass

    def send_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Accept')

    def log_message(self, fmt, *args):
        pass

if __name__ == '__main__':
    if len(sys.argv) > 1:
        LM_PORT = int(sys.argv[1])
    if len(sys.argv) > 2:
        SERVER_PORT = int(sys.argv[2])
    server = HTTPServer(('0.0.0.0', SERVER_PORT), ProxyHandler)
    print(f"""
\033[36m╔══════════════════════════════════════════════════╗
║   LM Studio Chat - 代理服务器已启动               ║
╠══════════════════════════════════════════════════╣
║   LM Studio:   http://localhost:{LM_PORT}             ║
║   本机访问:     http://localhost:{SERVER_PORT}             ║
║   局域网访问:   http://192.168.31.90:{SERVER_PORT}        ║
║   Tailscale:    http://100.73.174.72:{SERVER_PORT}       ║
╠══════════════════════════════════════════════════╣
║   手机浏览器打开上面的地址即可使用                 ║
║   按 Ctrl+C 停止服务器                            ║
╚══════════════════════════════════════════════════╝\033[0m
""")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()
