"""Local-only Maktaba Prototype 01 API and accessible browser interface.
Run: python app.py --db maktaba.db --port 8765
"""
from __future__ import annotations

import argparse
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import database

ROOT = Path(__file__).resolve().parent


def make_handler(db_path: Path, admin_token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "MaktabaPrototype/0.1"

        def _send(self, status: int, payload: dict | list):
            data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path in ('/', '/index.html'):
                html = (ROOT / 'index.html').read_text(encoding='utf-8').replace('__ADMIN_TOKEN__', admin_token)
                data = html.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type','text/html; charset=utf-8')
                self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif parsed.path == '/api/search':
                try:
                    query = parse_qs(parsed.query).get('q', [''])[0]
                    self._send(200, {'results': database.search(db_path,query)})
                except (ValueError,Exception) as err:
                    self._send(400, {'error': str(err)})
            elif parsed.path == '/api/documents':
                # Metadata only; never exposes draft or withdrawn full text.
                self._send(200, {'documents': database.documents(db_path)})
            elif parsed.path == '/api/health':
                self._send(200, {'ok': True, 'mode': 'local-only', 'ai': 'not-installed'})
            else:
                self._send(404, {'error':'Not found'})

        def do_POST(self):
            # A random secret is embedded in our same-origin page. Cross-site forms cannot
            # add this header. This is only a local prototype, not multi-user authentication.
            if not secrets.compare_digest(self.headers.get('X-Maktaba-Token',''), admin_token):
                self._send(403, {'error':'Missing or invalid local administration token'})
                return
            if self.headers.get('Content-Type','').split(';')[0].strip() != 'application/json':
                self._send(415, {'error':'Use application/json'})
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 200_000:
                    self._send(413, {'error':'Request too large or empty'})
                    return
                obj = json.loads(self.rfile.read(size).decode('utf-8'))
                parsed = urlparse(self.path)
                if parsed.path == '/api/documents':
                    doc_id = database.add_document(db_path, title=obj.get('title',''), body=obj.get('body',''),
                             creator=obj.get('creator',''), license=obj.get('license',''), source_url=obj.get('source_url',''))
                    self._send(201, {'id':doc_id,'status':'draft'})
                elif parsed.path in ('/api/approve','/api/withdraw'):
                    doc_id = obj.get('id')
                    if type(doc_id) is not int or doc_id <= 0:
                        raise ValueError('Document ID must be a positive integer')
                    status = 'approved' if parsed.path.endswith('approve') else 'withdrawn'
                    found = database.set_status(db_path, doc_id, status)
                    if not found:
                        self._send(404, {'error':'Document not found'})
                    else:
                        self._send(200, {'id':doc_id,'status':status})
                else:
                    self._send(404, {'error':'Not found'})
            except (ValueError,TypeError,UnicodeError,KeyError) as e:
                self._send(400, {'error':str(e)})

    return Handler


def main():
    parser=argparse.ArgumentParser(description='Run Maktaba Prototype 01 locally')
    parser.add_argument('--db', default=str(ROOT/'maktaba.db'))
    parser.add_argument('--port', type=int, default=8765)
    args=parser.parse_args()
    db_path=Path(args.db).resolve()
    database.initialize(db_path)
    token=secrets.token_urlsafe(32)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(db_path,token))
    print(f'Open http://127.0.0.1:{args.port} in your browser')
    print('Local-only demo; stop with Ctrl+C. No cloud or AI service used.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopping...')
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
