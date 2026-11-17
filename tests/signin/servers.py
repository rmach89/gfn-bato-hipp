import http.server, threading, sys
class Page(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class Callback(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        open('/tmp/callback-hit.txt', 'w').write(self.path + '\n')
        b = b'<html><body>NVIDIA app got the sign-in</body></html>'
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
import os; os.chdir(sys.argv[1])
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.2', 8800), Page).serve_forever, daemon=True).start()
http.server.ThreadingHTTPServer(('127.0.0.1', 8801), Callback).serve_forever()
