"""Read-only native telemetry endpoint. No fabricated Cinematic compatibility."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from athena_core import SCHEMA, canonical


def make_handler(snapshot: Path):
    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            b = canonical(value)
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(b)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route == '/':
                self.send_json(200, {'schema': SCHEMA, 'mode': 'fixture',
                    'notice': 'Diagnostic snapshot only. Cinematic adapter not implemented.',
                    'routes': ['/world', '/state']})
                return
            if route not in {'/world', '/state'}:
                self.send_json(404, {'error': 'not_found'})
                return
            try:
                value = json.loads(snapshot.read_text(encoding='utf-8'))
                if value.get('schema') != SCHEMA or value.get('mode') != 'fixture':
                    raise ValueError('unexpected schema or mode')
                self.send_json(200, value)
            except (OSError, ValueError, AttributeError):
                self.send_json(503, {'error': 'snapshot_unavailable'})
    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot', type=Path)
    p.add_argument('--port', type=int, default=8044)
    a = p.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', a.port), make_handler(a.snapshot)) as s:
        print(f'FIXTURE snapshot (not live research): http://127.0.0.1:{s.server_port}/state', flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
