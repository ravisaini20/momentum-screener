#!/usr/bin/env python3
"""Local page for the momentum screener, with a Refresh button and Trendlyne SWOT counts.

  python3 app.py        open http://127.0.0.1:8765 (Ctrl+C stops it)

Login needs a Zerodha KITE account. Only this computer can reach the page.
It reads data and never places orders."""
import json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request, webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import screener

ROOT = Path(__file__).resolve().parent
# the packages carry their own Kite CLI; otherwise use the installed one
KITE = ROOT.parent / 'runtime' / ('kite.exe' if os.name == 'nt' else 'kite')
KITE = str(KITE) if KITE.exists() else 'kite'
DATA, SWOT = ROOT / 'output' / 'latest.json', ROOT / 'data' / 'swot.json'
PORT = 8765
SWOT_DAYS = 7                                                 # fetch a stock's SWOT again only after this many days
URL = f'http://127.0.0.1:{PORT}/'
job = {'running': False, 'line': '', 'error': None}
job_lock, swot_lock = threading.Lock(), threading.Lock()

def today(): return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime('%Y-%m-%d')

def refresh():
    lines = []
    try:
        p = subprocess.Popen([sys.executable, '-u', str(ROOT / 'screener.py'), '--no-open'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        for x in p.stdout:
            if x.strip(): lines.append(x.strip()); job['line'] = x.strip()
        job['error'] = None if p.wait() == 0 else ' '.join(lines[-1:]) or 'The screener stopped without a message.'
    except Exception as e: job['error'] = repr(e)
    finally: job['running'] = False

def parse_swot(html):
    out = {}
    for key, cls in (('s', 'strengths'), ('w', 'weakness'), ('o', 'opportunity'), ('t', 'threats')):
        m = re.search(rf'class="swot_cards {cls}-fill".*?class="tag_number"[^>]*>\s*(\d+)\s*<', html, re.S)
        if not m: raise ValueError('Trendlyne has no SWOT for this stock, or its page layout changed')
        out[key] = int(m.group(1))
    return out

def swot(symbol):
    with swot_lock:                                           # one request at a time; each stock is kept for SWOT_DAYS
        saved = json.loads(SWOT.read_text(encoding='utf-8')) if SWOT.exists() else {}
        if 'data' in saved: saved = {k: {**v, 'day': saved['day']} for k, v in saved['data'].items()}     # older file format
        old = saved.get(symbol)
        if not old or (datetime.fromisoformat(today()) - datetime.fromisoformat(old['day'])).days >= SWOT_DAYS:
            req = urllib.request.Request(f'https://trendlyne.com/web-widget/swot-widget/Poppins/{urllib.parse.quote(symbol, safe="")}/', headers={'User-Agent': 'Mozilla/5.0'})
            saved[symbol] = {**parse_swot(urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')), 'day': today()}
            SWOT.write_text(json.dumps(saved), encoding='utf-8'); time.sleep(.5)
        return saved[symbol]

_prices = {'mtime': None, 'data': {}}
def closes(symbol):
    path = ROOT / 'data' / 'prices.json'; t = path.stat().st_mtime
    if _prices['mtime'] != t: _prices.update(data=json.loads(path.read_text(encoding='utf-8'))['data'], mtime=t)
    last = json.loads(DATA.read_text(encoding='utf-8'))['date']      # the same last day as the ranking
    return [[r[0], r[1]] for r in _prices['data'].get(symbol) or [] if r[0] <= last]

hist_lock = threading.Lock()
def history(symbol):
    """Every daily close Kite has for one stock, saved until the ranking moves to a newer day"""
    page = json.loads(DATA.read_text(encoding='utf-8')); last = page['date']
    if symbol not in [x['symbol'] for x in page['ranked'] + page['check']]: raise LookupError('Unknown stock.')
    path = ROOT / 'data' / 'history' / f'{symbol}.json'
    with hist_lock:
        if path.exists():
            saved = json.loads(path.read_text(encoding='utf-8'))
            if saved['last'] == last: return saved['rows']
        token = json.loads((ROOT / 'data' / 'tokens.json').read_text(encoding='utf-8'))['token'][symbol]
        rows, end = [], datetime.fromisoformat(last)
        while end.year >= 1990:                               # Kite limits one request to about 2,000 days
            start = end - timedelta(days=1800)
            for attempt in range(3):
                code, out, err = screener.kite('historical', 'candles', '--instrument-token', str(token), '--interval', 'day',
                                               '--from', f'{start:%Y-%m-%d} 00:00:00', '--to', f'{end:%Y-%m-%d} 23:59:59', '--json')
                time.sleep(.4)
                if code == 0 or 'session expired' in err: break
                time.sleep(1 + attempt)
            if code: raise RuntimeError('Sign in again: close the app, start it, and follow the prompt.' if 'session expired' in err else f'Kite said: {err}')
            part = [[c[0][:10], c[4]] for c in json.loads(out)['candles']]
            if not part: break
            rows = part + rows; end = start - timedelta(days=1)
        if not rows: raise RuntimeError('Kite returned no history for this stock.')
        path.parent.mkdir(exist_ok=True); path.write_text(json.dumps({'last': last, 'rows': rows}), encoding='utf-8')
        return rows

def displayed(symbol):
    """SWOT is only looked up for stocks that one of the on-screen lists shows"""
    page = json.loads(DATA.read_text(encoding='utf-8')); top = page['cfg']['top']
    return any(symbol in [x['symbol'] for x in page['ranked'] if g in x['groups']][:top] for g in page['cfg']['indices'])

def sign_in():
    try: ok = subprocess.run([KITE, 'user', 'profile', '--json'], capture_output=True, timeout=60).returncode == 0
    except FileNotFoundError: sys.exit('The Kite CLI was not found. See README.md.')
    except subprocess.TimeoutExpired: ok = False
    if ok: return print('Signed in to Kite.')
    print('\nLogin needs a KITE account (Zerodha).\nYour user ID, password and 2FA code go to the Kite CLI, not to this tool.\nWithout signing in you can still see the last saved results.\n')
    if sys.stdin and sys.stdin.isatty() and input('Press Enter to sign in, or type S then Enter to skip: ').strip().lower() != 's':
        subprocess.call([KITE, 'auth', 'login'])

class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != 'nt'                     # on Windows, reuse would let two copies share the port

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind='application/json'):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type', kind + '; charset=utf-8'); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(body)
    def local(self): return self.headers.get('Host') in (f'127.0.0.1:{PORT}', f'localhost:{PORT}')
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if not self.local(): return self.send(403, {'error': 'local use only'})
        if u.path == '/': return self.send(200, (ROOT / 'template.html').read_text(encoding='utf-8').replace('__DATA__', DATA.read_text(encoding='utf-8')).encode(), 'text/html')
        if u.path == '/about': return self.send(200, (ROOT / 'about.html').read_bytes(), 'text/html')
        if u.path == '/status': return self.send(200, job)
        if u.path == '/chart':
            try: rows = closes(urllib.parse.parse_qs(u.query).get('s', [''])[0])
            except (OSError, ValueError, KeyError): rows = []
            return self.send(200, rows) if rows else self.send(404, {'error': 'No saved prices for this stock. Click Refresh data.'})
        if u.path == '/history':
            try: return self.send(200, history(urllib.parse.parse_qs(u.query).get('s', [''])[0]))
            except LookupError as e: return self.send(404, {'error': str(e)})
            except Exception as e: return self.send(502, {'error': str(e)})
        if u.path == '/swot':
            s = urllib.parse.parse_qs(u.query).get('s', [''])[0]
            if not displayed(s): return self.send(404, {'error': 'not in a displayed list'})
            try: return self.send(200, swot(s))
            except Exception as e: return self.send(502, {'error': str(e)})
        self.send(404, {'error': 'not found'})
    def do_POST(self):
        if not self.local() or self.path != '/refresh' or self.headers.get('X-Screener') != '1': return self.send(403, {'error': 'not allowed'})
        with job_lock:
            if not job['running']:
                job.update(running=True, line='Starting...', error=None); threading.Thread(target=refresh, daemon=True).start()
        self.send(200, job)
    def log_message(self, *a): pass

if __name__ == '__main__':
    try: server = Server(('127.0.0.1', PORT), Handler)
    except OSError:
        print('Already running, opening', URL); webbrowser.open(URL); sys.exit()
    sign_in()
    if not DATA.exists() and subprocess.call([sys.executable, str(ROOT / 'screener.py'), '--no-open']): sys.exit(1)
    print(f'Screener: {URL}\nKeep this window open. Press Ctrl+C to stop.', flush=True)
    if '--no-open' not in sys.argv: webbrowser.open(URL)
    try: server.serve_forever()
    except KeyboardInterrupt: print('\nStopped.')
