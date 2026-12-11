"""Local read-only preview of the actual MOCK diagnostic frame. No motor or API."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json
ROOT=Path(__file__).resolve().parent

def payloads():
    html=(ROOT/'acre_st040_athena_cinematic.html').read_text(encoding='utf-8')
    banner='<div style="padding:7px 12px;background:#30291d;color:#ffde98;font:12px system-ui;position:relative;z-index:5">PREVIEW LOCAL · quadro gravado de diagnóstico sintético MOCK · nenhuma campanha ativa</div>'
    html=html.replace('<body>','<body>'+banner,1)
    base=ROOT/'validation_r931/preview'
    state=(base/'state.json').read_bytes()
    return {'/':('text/html; charset=utf-8',html.encode()),'/state':('application/json',state),'/world':('application/json',(base/'world.json').read_bytes()),'/startup':('application/json',json.dumps({'stage':'Prévia MOCK gravada, sem motor ativo','tick':json.loads(state)['tick'],'frame_age_seconds':0}).encode())}

def main():
    from metis_storage import confined
    confined(ROOT,0)
    content=payloads()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            r=content.get(urlsplit(self.path).path)
            if r is None:self.send_error(404);return
            typ,data=r;self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    with ThreadingHTTPServer(('127.0.0.1',8056),Handler) as server:
        print('Prévia local gravada (MOCK, sem API): http://127.0.0.1:8056/ | Ctrl+C para encerrar',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
