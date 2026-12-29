#!/usr/bin/env python3
"""12-1 month momentum screener. Read-only: it never places orders.

  python3 screener.py             fetch the latest prices, rank, open the page
  python3 screener.py --refresh   download prices again even if already done today
  python3 screener.py --no-open   do not open the browser

Settings are in config.json; the page layout is in template.html."""
import argparse, csv, json, os, re, subprocess, sys, threading, time, urllib.request, webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE, OUT = ROOT / 'data', ROOT / 'output'
# the packages carry their own Kite CLI; otherwise use the installed one
KITE = ROOT.parent / 'runtime' / ('kite.exe' if os.name == 'nt' else 'kite')
KITE = str(KITE) if KITE.exists() else 'kite'
CFG = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
LOOK, SKIP = CFG['lookback_days'], CFG['skip_days']
NOW = datetime.now(timezone(timedelta(hours=5, minutes=30)))
TODAY = NOW.strftime('%Y-%m-%d')
CLOSED = (NOW.hour, NOW.minute) >= (15, 45)       # before this, today's candle is incomplete
GAP = 0.36                                        # seconds between requests: under 3 per second
_lock = threading.Lock(); _next = [0.0]

def kite(*args):
    r = subprocess.run([KITE, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90)
    text = (r.stderr or r.stdout).strip()
    found = re.search(r'"message"\s*:\s*"([^"]+)"', text)
    return r.returncode, r.stdout, found.group(1) if found else ' '.join(text.split())[:300]

def candles(token):
    start = (NOW - timedelta(days=int(LOOK * 1.5) + 45)).strftime('%Y-%m-%d')
    for attempt in range(4):
        with _lock:
            wait = max(0, _next[0] - time.monotonic()); _next[0] = time.monotonic() + wait + GAP
        time.sleep(wait)
        try:
            code, out, err = kite('historical', 'candles', '--instrument-token', str(token), '--interval', 'day',
                                  '--from', start + ' 00:00:00', '--to', TODAY + ' 23:59:59', '--json')
            if code == 0:
                return [[c[0][:10], c[4], c[5]] for c in json.loads(out)['candles'] if c[0][:10] < TODAY or CLOSED]
        except (subprocess.TimeoutExpired, ValueError, KeyError) as e: err = repr(e)
        if 'session expired' in err or 'auth login' in err: break
        time.sleep(1 + 2 * attempt)
    raise RuntimeError(err)

def members(name):
    path = BASE / f'{name}.csv'
    try:
        req = urllib.request.Request(f'https://nsearchives.nseindia.com/content/indices/ind_{name}list.csv', headers={'User-Agent': 'Mozilla/5.0'})
        text = urllib.request.urlopen(req, timeout=30).read().decode('utf-8-sig')
        if 'Symbol' not in text.splitlines()[0]: raise ValueError('unexpected file')
        path.write_text(text, encoding='utf-8')
    except Exception as e:
        if not path.exists(): sys.exit(f'Could not download the {name} list from NSE: {e}')
        print(f'Warning: NSE list download failed ({e}); using the saved copy.')
    return list(csv.DictReader(path.read_text(encoding='utf-8').splitlines()))

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--refresh', action='store_true'); a.add_argument('--no-open', action='store_true')
    a = a.parse_args(); BASE.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    try: nifty = candles(256265)                  # also checks the login
    except FileNotFoundError: sys.exit('kite command not found.')
    except RuntimeError as e: sys.exit(f'Kite said: {e}. If you are signed out, run kite auth login in a terminal, then click Refresh again.')
    lists = {k: members(k) for k in CFG['indices']}
    info = {r['Symbol']: r for rows in lists.values() for r in rows}
    groups = {s: [k for k in lists if any(r['Symbol'] == s for r in lists[k])] for s in info}

    tpath = BASE / 'tokens.json'; saved = json.loads(tpath.read_text(encoding='utf-8')) if tpath.exists() else {}
    if a.refresh or saved.get('day') != TODAY:
        big = BASE / 'instruments.tmp.json'
        code, _, err = kite('market', 'instruments', '--out', str(big))
        if code: sys.exit('Could not download instruments: ' + err)
        saved = {'day': TODAY, 'token': {i['tradingsymbol']: i['instrument_token'] for i in json.loads(big.read_text(encoding='utf-8')) if i['exchange'] == 'NSE'}}
        tpath.write_text(json.dumps(saved), encoding='utf-8'); big.unlink()
    token = saved['token']

    cpath = BASE / 'prices.json'; key = f'{TODAY}-{"closed" if CLOSED else "open"}-{LOOK}'
    cache = json.loads(cpath.read_text(encoding='utf-8')) if cpath.exists() and not a.refresh else {}
    if cache.get('key') != key: cache = {'key': key, 'data': {}}
    data = cache['data']; failed = []
    todo = [s for s in info if s in token and s not in data]
    if todo: print(f"Downloading {len(todo)} stocks, at least {len(todo) * GAP / 60:.0f} min at Kite's rate limit...", flush=True)
    def get(s):
        try: data[s] = candles(token[s])
        except Exception as e: failed.append(f'{s} ({e})')
    with ThreadPoolExecutor(4) as ex:
        for n, _ in enumerate(ex.map(get, todo), 1):
            if n % 20 == 0: print(f'Downloaded {n} of {len(todo)} stocks', flush=True)
    cpath.write_text(json.dumps(cache), encoding='utf-8')

    last = nifty[-1][0]; ranked, check, short, stale = [], [], [], []
    for s, r in info.items():
        d = data.get(s)
        if not d: continue
        if d[-1][0] != last: stale.append(s); continue
        if len(d) < LOOK + 1: short.append(s); continue
        d = d[-(LOOK + 1):]; c = [x[1] for x in d]
        x = dict(symbol=s, name=r['Company Name'], industry=r['Industry'], groups=groups[s], score=c[-1 - SKIP] / c[0] - 1, month=c[-1] / c[-1 - SKIP] - 1,
                 price=c[-1], turnover=sum(p * v for _, p, v in d[-20:]) / 20 / 1e7, high=c[-1] / max(c) - 1)
        jump = max((abs(c[i] / c[i-1] - 1), d[i][0]) for i in range(1, len(c)))
        if jump[0] > CFG['max_one_day_move']: x['jump'] = jump; check.append(x)   # maybe an unadjusted split, bonus or demerger
        else: ranked.append(x)
    ranked.sort(key=lambda x: -x['score']); check.sort(key=lambda x: -x['score'])
    if not ranked: sys.exit('No stocks could be ranked.')

    nc = [x[1] for x in nifty]
    done = {x['symbol'] for x in ranked + check}
    why = lambda s: 'short' if s in short else 'stale' if s in stale else 'missing' if s not in token else 'failed'
    unranked = [dict(symbol=s, name=r['Company Name'], industry=r['Industry'], groups=groups[s], why=why(s)) for s, r in info.items() if s not in done]
    skipped = {'short': len(short), 'check': len(check), 'stale': len(stale), 'failed': len(failed), 'missing': sum(s not in token for s in info)}
    page = dict(date=last, nifty=nc[-1], uptrend=nc[-1] > sum(nc[-200:]) / 200, cfg=CFG, ranked=ranked, check=check, unranked=unranked, skipped=skipped, total=len(info))
    blob = json.dumps(page).replace('<', '\\u003c')
    (OUT / 'latest.json').write_text(blob, encoding='utf-8')
    html = OUT / 'index.html'; html.write_text((ROOT / 'template.html').read_text(encoding='utf-8').replace('__DATA__', blob), encoding='utf-8')
    with (OUT / f'ranking_{last}.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['rank_all', 'symbol', 'company', 'score_pct', 'last_month_pct', 'price', 'turnover_cr_per_day', 'industry', 'indices'])
        for n, x in enumerate(ranked, 1): w.writerow([n, x['symbol'], x['name'], round(100*x['score'], 2), round(100*x['month'], 2), x['price'], round(x['turnover'], 1), x['industry'], ' '.join(x['groups'])])

    g = CFG['default_filter']
    for g in dict.fromkeys([g, 'nifty500']):
        print(f"\n{CFG['indices'].get(g, g)}, top {CFG['top']}, prices up to {last}")
        for n, x in enumerate([x for x in ranked if g in x['groups']][:CFG['top']], 1):
            print(f'{n:>3} {x["symbol"]:<13}{x["score"]:>+7.0%}  last month {x["month"]:>+6.1%}  Rs {x["price"]:>10,.2f}  {x["turnover"]:>6,.0f} cr/day  {x["industry"]}')
    print(f'\nRanked {len(ranked)} of {len(info)}. Skipped: {skipped}')
    if failed: print('Failed:', '; '.join(failed[:5]), '\nRun again to retry only these.')
    print(f'Page: {html}')
    if not a.no_open: webbrowser.open(html.as_uri())

if __name__ == '__main__': main()
