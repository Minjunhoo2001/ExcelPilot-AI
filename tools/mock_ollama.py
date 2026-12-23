"""Explicit test-only fake Ollama endpoint. Never used by normal startup."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def send_json(self,obj):
        raw=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path!="/api/tags": self.send_error(404);return
        self.send_json({"models":[{"name":"qwen3:4b"}]})
    def do_POST(self):
        if self.path!="/api/chat": self.send_error(404);return
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ctx=json.loads(data["messages"][-1]["content"])
        if ctx["mode"]=="explain": result={"action":"explain","formula":"","message":"模拟：公式通过销量乘以单价计算收入。"}
        elif ctx["selection"].startswith("F2"): result={"action":"formula","formula":"=E2*1.05","message":"模拟：收入乘以 1.05"}
        elif ctx["selection"].startswith("E9"): result={"action":"formula","formula":"=SUM(E2:E7)","message":"模拟：汇总收入"}
        else: result={"action":"formula","formula":"=C2*D2","message":"模拟：销量乘以单价"}
        self.send_json({"message":{"content":json.dumps(result,ensure_ascii=False)},"done":True,"done_reason":"stop"})

if __name__=="__main__":
    HTTPServer(("127.0.0.1",11434),Handler).serve_forever()
