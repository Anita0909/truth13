"""Local game server. Python 3.10+; no external dependencies."""
import argparse, getpass, json, os, secrets, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from case_data import INTRO, EVIDENCE, OPENING
from engine import Game, groq_judge, demo_judge

ROOT=Path(__file__).resolve().parent
STATIC=ROOT/'static'
TYPES={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp'}

class GameServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self, address, judge, demo=False, public=False, trace=False):
        super().__init__(address, Handler)
        self.judge=judge; self.demo=demo; self.public=public; self.trace=trace and not public; self.games={}; self.lock=threading.Lock(); self.slots=threading.BoundedSemaphore(6)
    def new_game(self):
        with self.lock:
            now=time.monotonic()
            for token,(game,lock,created) in list(self.games.items()):
                if now-created>7200 and not lock.locked(): self.games.pop(token,None)
            if len(self.games)>=100: raise RuntimeError('目前遊戲場次已滿，請稍後重試。')
            token=secrets.token_urlsafe(24); self.games[token]=(Game(),threading.Lock(),now)
            return token

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):
        pass
    def respond(self,obj,status=200):
        data=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/health': return self.respond({'ok':True})
        if path=='/api/info': return self.respond({'intro':INTRO,'evidence':EVIDENCE,'demo':self.server.demo,'byok':self.server.public})
        if path=='/': file=STATIC/'index.html'
        elif path.startswith('/static/'):
            file=(STATIC/path.removeprefix('/static/')).resolve()
            if file.parent!=STATIC.resolve(): return self.send_error(404)
        else: return self.send_error(404)
        if not file.is_file() or file.suffix not in TYPES: return self.send_error(404)
        data=file.read_bytes(); self.send_response(200); self.send_header('Content-Type',TYPES[file.suffix]); self.send_header('Content-Length',str(len(data))); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        path=urlsplit(self.path).path
        try:
            if self.server.public and self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json':
                return self.respond({'error':'請使用遊戲網站。'},415)
            size=int(self.headers.get('Content-Length','0'))
            if size>4096 or size<0: return self.respond({'error':'請求過長。'},400)
            data=json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(data,dict): raise ValueError('請求格式錯誤。')
            if self.server.public:
                key=data.pop('api_key', '')
                if path in ('/api/start','/api/ask') and not valid_key(key):
                    return self.respond({'error':'請輸入自己的有效 Groq API Key。'},400)
            if path=='/api/close':
                token=data.get('session')
                with self.server.lock:
                    entry=self.server.games.get(token) if isinstance(token,str) else None
                    if entry and not entry[1].locked(): self.server.games.pop(token,None)
                return self.respond({'ok':True})
            if path=='/api/start':
                old=data.get('session')
                if isinstance(old,str):
                    with self.server.lock:
                        entry=self.server.games.get(old)
                        if entry and not entry[1].locked(): self.server.games.pop(old,None)
                token=self.server.new_game()
                return self.respond({'session':token,'remaining':13,'reply':OPENING,'expression':'sad'})
            if path!='/api/ask': return self.respond({'error':'無此功能。'},404)
            token=data.get('session')
            if not isinstance(token,str): raise ValueError('請先開始審訊。')
            with self.server.lock: entry=self.server.games.get(token)
            if not entry: return self.respond({'error':'場次已不存在，請重新開始。'},404)
            game,lock,created=entry
            if time.monotonic()-created>7200: return self.respond({'error':'遊戲場次已逾時，請重新開始。'},404)
            if not lock.acquire(blocking=False): return self.respond({'error':'上一問仍在處理中。'},409)
            try:
                if not self.server.slots.acquire(blocking=False): return self.respond({'error':'目前玩家較多，請稍後再問。'},503)
                try:
                    judge=groq_judge(key) if self.server.public else self.server.judge
                    result=game.turn(data.get('question'),judge)
                    if self.server.trace:
                        print(f"第 {game.turns} 問｜狀態 {game.stage}｜理 {sorted(game.rational)}｜情 {sorted(game.emotional)}",flush=True)
                    return self.respond(result)
                finally: self.server.slots.release()
            finally: lock.release()
        except (ValueError,TypeError,UnicodeDecodeError) as exc: return self.respond({'error':str(exc)},400)
        except RuntimeError as exc: return self.respond({'error':str(exc)},502)
        except Exception:
            return self.respond({'error':'程式處理失敗。請重試；這次未計入問話。'},500)


def valid_key(key):
    return isinstance(key,str) and 8<=len(key)<=200 and key.startswith('gsk_') and key.isascii() and not any(c.isspace() for c in key)

def main():
    parser=argparse.ArgumentParser(description='真相倒數13秒')
    parser.add_argument('--public',action='store_true',help='公開網站：每位玩家自行輸入 Groq 金鑰')
    parser.add_argument('--demo',action='store_true',help='離線測試替身（非 AI）')
    parser.add_argument('--host',default='127.0.0.1'); parser.add_argument('--port',type=int,default=int(os.getenv('PORT','8000')))
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--trace',action='store_true',help='本機測試：CMD 顯示累積分類及角色狀態，不顯示金鑰或問話')
    args=parser.parse_args()
    if args.public and args.demo: parser.error('公開模式與離線測試模式不能同時使用')
    if args.public: judge=None
    elif args.demo: judge=demo_judge
    else:
        key=os.getenv('GROQ_API_KEY','').strip()
        if not key:
            key=getpass.getpass('請貼上 Groq API key（不顯示文字，貼上後按 Enter）：').strip()
        if not valid_key(key):
            print('金鑰格式不正確，請重新啟動。'); return
        judge=groq_judge(key)
    try: server=GameServer((args.host,args.port),judge,args.demo,args.public,args.trace)
    except OSError: print('無法啟動：連接埠可能已被使用。請改用 --port 8001。'); return
    url=f'http://127.0.0.1:{args.port}'
    print(f'真相倒數13秒 V1.6｜{"公開自備金鑰模式" if args.public else "離線測試模式（非 AI）" if args.demo else "Groq AI 模式"}\n開啟 {url}\n按 Ctrl+C 停止服務。',flush=True)
    if not args.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=='__main__': main()
