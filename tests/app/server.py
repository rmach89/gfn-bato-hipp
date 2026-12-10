import http.server, json, sys, os
LOG=sys.argv[2]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        if self.path.startswith('/graphql'):
            body=json.dumps({"data":{"panels":[{"sections":[{"items":[{"app":{"id":"9001","title":"Hades","variants":[{"id":"100003","appStore":"STEAM","shortName":"hades","gfn":{"library":{"selected":True}}}]}},{"app":{"id":"9002","title":"Celeste","variants":[{"id":"100005","appStore":"EPIC","gfn":{"library":{"selected":True}}}]}}]}]}]}}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body);return
        if self.path.startswith('/google-signin'):
            # a stand-in for Google's sign-in page: says what identity it got
            got={k.lower():v for k,v in self.headers.items() if k.lower()=='user-agent' or k.lower().startswith('sec-ch-ua')}
            body=("<html><body><h1>Sign in</h1><script>window.got="+json.dumps(got)+";window.seen={ua:navigator.userAgent,uad:'userAgentData' in navigator,chrome:!!window.chrome,vendor:navigator.vendor,platform:navigator.platform};</script></body></html>").encode()
            self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body);return
        b=open(os.path.join(os.path.dirname(__file__),'site.html'),'rb').read()
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b)
    def do_POST(self):
        n=int(self.headers.get('Content-Length') or 0);d=self.rfile.read(n)
        open(LOG,'a').write(json.dumps({"path":self.path,"body":d.decode(),"ua":self.headers.get('User-Agent'),"chua":self.headers.get('sec-ch-ua')})+"\n")
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{}')
http.server.ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()
