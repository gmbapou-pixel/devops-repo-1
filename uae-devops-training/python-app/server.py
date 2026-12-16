"""Small classroom HTTP server. MongoDB access is injected for unit tests.
Not a production application: no user accounts, authorization, or CSRF protection.
"""
import json, os, re, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

BASE = Path(__file__).resolve().parent
VERSION = (BASE / 'VERSION').read_text().strip()
COLORS = {'blue':'#2563eb', 'purple':'#9333ea', 'green':'#059669', 'orange':'#ea580c'}

def settings():
    color = os.getenv('THEME_COLOR', 'blue')
    theme = COLORS.get(color, color if re.fullmatch(r'#[0-9a-fA-F]{6}', color) else COLORS['blue'])
    return {'title':os.getenv('APP_TITLE','UAE DevOps Colour Lab'),
            'message':os.getenv('WELCOME_MESSAGE','Build. Ship. Learn.'),
            'environment':os.getenv('APP_ENV','development'),
            'track':os.getenv('RELEASE_TRACK','stable'),
            'feature_banner':os.getenv('FEATURE_BANNER','true').lower()=='true',
            'theme':theme, 'version':VERSION,
            'hostname':os.getenv('POD_NAME',socket.gethostname())}

def live_config():
    path=Path(os.getenv('LIVE_CONFIG_PATH','/config/banner.json'))
    try:
        data=json.loads(path.read_text())
        return str(data.get('message','No mounted message'))[:200]
    except (OSError, ValueError, AttributeError):
        return 'Mount a ConfigMap here to change this text without restarting.'

def make_handler(collection, ping):
    # Shared only within this single web process; reset on container restart.
    state={'fail':False}
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            print(json.dumps({'path':self.path,'message':fmt % args}),flush=True)
        def reply(self, code, data, content_type='application/json'):
            body=json.dumps(data).encode() if content_type=='application/json' else data
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-App-Version',VERSION)
            self.send_header('X-Pod-Name',settings()['hostname'])
            self.end_headers(); self.wfile.write(body)
        def body(self):
            length=int(self.headers.get('Content-Length','0'))
            if length<0 or length>4096: raise ValueError('Body too large')
            value=json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(value,dict): raise ValueError('JSON object required')
            return value
        def do_GET(self):
            path=urlparse(self.path).path
            if path=='/healthz':
                self.reply(503 if state['fail'] else 200,{'alive':not state['fail']}); return
            if path=='/api/info':
                self.reply(200,{**settings(),'live_message':live_config()}); return
            if path in ('/readyz','/api/tasks'):
                if state['fail']: self.reply(503,{'error':'Injected classroom failure'}); return
                try:
                    ping()
                    if path=='/readyz': self.reply(200,{'ready':True})
                    else: self.reply(200,list(collection.find({}, {'_id':0}).sort('created',-1).limit(100)))
                except Exception:
                    self.reply(503,{'error':'Database unavailable; inspect configuration and logs'})
                return
            if path=='/': self.reply(200,(BASE/'static/index.html').read_bytes(),'text/html; charset=utf-8'); return
            self.reply(404,{'error':'Not found'})
        def do_POST(self):
            path=urlparse(self.path).path
            if path=='/demo/fail':
                if os.getenv('ENABLE_DEMO_FAILURES','false').lower()!='true':
                    self.reply(403,{'error':'Demo failure endpoint disabled'}); return
                with lock: state['fail']=True
                self.reply(200,{'message':'This process will fail health checks until restarted'}); return
            if path!='/api/tasks': self.reply(404,{'error':'Not found'}); return
            try:
                data=self.body(); title=data.get('title','')
                if not isinstance(title,str) or not 1<=len(title.strip())<=120:
                    self.reply(400,{'error':'Title must contain 1 to 120 characters'}); return
            except (ValueError,TypeError): self.reply(400,{'error':'Invalid JSON request'}); return
            task={'id':str(uuid4()),'title':title.strip(),'done':False,'created':time.time()}
            try:
                ping(); collection.insert_one(task.copy()); self.reply(201,task)
            except Exception: self.reply(503,{'error':'Database unavailable'})
        def do_PATCH(self):
            self.change_task(delete=False)
        def do_DELETE(self):
            self.change_task(delete=True)
        def change_task(self,delete):
            match=re.fullmatch(r'/api/tasks/([0-9a-f-]{36})',urlparse(self.path).path)
            if not match: self.reply(404,{'error':'Not found'}); return
            try:
                if delete: result=collection.delete_one({'id':match[1]}); found=result.deleted_count
                else:
                    data=self.body()
                    if type(data.get('done')) is not bool: self.reply(400,{'error':'done must be boolean'}); return
                    result=collection.update_one({'id':match[1]},{'$set':{'done':data['done']}}); found=result.matched_count
                self.reply(200 if found else 404,{'ok':bool(found)})
            except (ValueError,TypeError): self.reply(400,{'error':'Invalid JSON request'})
            except Exception: self.reply(503,{'error':'Database unavailable'})
    return Handler

def main():
    from pymongo import MongoClient
    client=MongoClient(os.environ['MONGO_URI'],serverSelectionTimeoutMS=1500)
    db=client.get_database('training')
    server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),
        make_handler(db.tasks,lambda:client.admin.command('ping')))
    print(json.dumps({'event':'listening','port':server.server_port,'version':VERSION}),flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); client.close()

if __name__=='__main__': main()
