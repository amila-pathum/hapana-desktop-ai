import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src/hapana"))
from ollama_client import MODEL, OllamaError, check_model, stream_chat

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        assert self.path=="/api/tags"
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"models":[{"name":MODEL}]}).encode())
    def do_POST(self):
        assert self.path=="/api/chat"
        payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.last_payload=payload
        scenario=payload["messages"][-1]["content"]
        if scenario=="missing":
            self.send_response(404); self.end_headers(); self.wfile.write(b'{"error":"model not found"}'); return
        self.send_response(200); self.send_header("Content-Type","application/x-ndjson"); self.end_headers()
        if scenario=="broken":
            self.wfile.write(b'{"message":{"content":"Half"},"done":false}\n'); return
        if scenario=="error":
            self.wfile.write(b'{"error":"model failed"}\n'); return
        if scenario=="invalid":
            self.wfile.write(b'not json\n'); return
        for msg in ("Hello", " there", " 🐾"):
            self.wfile.write(json.dumps({"message":{"content":msg},"done":False}).encode()+b"\n")
            self.wfile.flush()
        self.wfile.write(b'{"message":{"content":""},"done":true}\n')

class OllamaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.port=cls.server.server_address[1]
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
    def test_stream_and_existing_history(self):
        history=[{"role":"system","content":"Mentor"},{"role":"user","content":"previous question"},
                 {"role":"assistant","content":"previous answer"},{"role":"user","content":"hello"}]
        self.assertEqual(list(stream_chat(history,port=self.port)),["Hello"," there"," 🐾"])
        self.assertEqual(self.server.last_payload,{"model":MODEL,"messages":history,"stream":True,
                         "options":{"temperature":0,"num_predict":500}})
    def test_model_check(self):
        self.assertIn(MODEL,check_model(port=self.port))
    def test_errors(self):
        for prompt,expected in (("missing","Model unavailable"),("broken","before completing"),("error","model failed"),("invalid","invalid streaming")):
            with self.subTest(prompt=prompt), self.assertRaisesRegex(OllamaError,expected):
                list(stream_chat([{"role":"user","content":prompt}],port=self.port))
    def test_unavailable(self):
        # Port 0 cannot be used as a destination service.
        with self.assertRaises(OllamaError): check_model(port=0)

if __name__=="__main__": unittest.main(verbosity=2)
