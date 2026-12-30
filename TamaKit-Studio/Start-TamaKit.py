"""Run the reviewed, local-only browser edition."""
import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
PREFIX = 'TamaKit-Studio/site/'
TYPES = {'.js':'text/javascript', '.mjs':'text/javascript', '.html':'text/html',
         '.css':'text/css', '.wasm':'application/wasm', '.svg':'image/svg+xml',
         '.json':'application/json', '.zip':'application/zip', '.txt':'text/plain'}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        name = 'index.html' if path == '/' else path[1:]
        expected = self.server.reviewed.get(name)
        if not expected or self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'):
            return self.send_error(404)
        file = ROOT / 'site' / name
        if file.resolve() != file or not file.is_file():
            return self.send_error(404)
        data = file.read_bytes()
        if sha256(data).hexdigest() != expected:
            return self.send_error(409, 'File changed. Extract a fresh copy.')
        self.send_response(200)
        self.send_header('Content-Type', TYPES.get(file.suffix,'text/plain'))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    do_HEAD = do_GET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-open',action='store_true')
    parser.add_argument('--port',type=int,default=18842,help='Use the same port each time to keep browser storage.')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Choose a port between 1024 and 65535.')
    inventory = ROOT / 'TamaKit/tools/approved.json'
    if not inventory.is_file():
        parser.error('Extract the entire archive first.')
    try:
        local = ThreadingHTTPServer(('127.0.0.1', args.port), Site)
    except OSError as exc:
        parser.error(f'Cannot start on port {args.port}. Close any previous instance or choose --port 18843. {exc}')
    with local as server:
        server.reviewed = {key[len(PREFIX):]:digest for key,digest in json.loads(inventory.read_text()).items()
                           if key.startswith(PREFIX) and '!' not in key}
        url = f'http://127.0.0.1:{args.port}/'
        print('Open', url, 'in your browser. Press Ctrl+C here to stop.', flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == '__main__':
    main()
