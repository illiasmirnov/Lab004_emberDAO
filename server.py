from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json, os
from bench import run, save, safety_checks
ROOT=Path(__file__).resolve().parent
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'web'),**kw)
    def do_GET(self):
        if self.path=='/api/results':
            p=ROOT/'results'/'benchmark.json'
            self.reply(json.loads(p.read_text(encoding='utf-8')) if p.exists() else {})
        else: super().do_GET()
    def do_POST(self):
        if self.path!='/api/run': self.send_error(404); return
        result=run(); result['security']=safety_checks(); save(result,ROOT/'results'); self.reply(result)
    def reply(self,data):
        b=json.dumps(data,ensure_ascii=False).encode(); self.send_response(200); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
if __name__=='__main__':
    port=int(os.environ.get('PORT','8080')); print(f'EmberDAO Lab 4: http://127.0.0.1:{port}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
