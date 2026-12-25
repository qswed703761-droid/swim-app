"""抓中華泳協成績查詢頁的 10及以下男子成績，寫成 live.json 給 live/index.html 用。

一次性：python3 live/fetch.py --activity 181 --out live.json
持續：  加 --until 14:00（台灣時間），每 --every 秒抓一次，內容有變才執行 --on-change 指令。
"""
import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from compare import mark
from telegram import notify

TZ = dt.timezone(dt.timedelta(hours=8))
GROUP = '10及以下歲級男子'
GRID = 'ctl00$ContentPlaceHolder1$GridView1'


def now():
    return dt.datetime.now(TZ)


def get(url, data=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, body, {'User-Agent': 'Mozilla/5.0'})
    for wait in (2, 6, None):  # 官網偶爾會斷線，重試兩次
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read().decode('utf8', 'replace')
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', s))).strip()


def table(page):
    for r in re.findall(r'<tr.*?</tr>', page, re.S):
        c = [clean(x) for x in re.findall(r'<td.*?</td>', r, re.S)]
        if len(c) == 13:  # 114 年以前沒有分段成績欄
            c.insert(8, '')
        if len(c) == 14 and c[0].isdigit():
            yield c


def form(page):
    out = {}
    for tag in re.findall(r'<input[^>]*type="hidden"[^>]*>', page):
        name, val = re.search(r'name="([^"]*)"', tag), re.search(r'value="([^"]*)"', tag)
        if name:
            out[name[1]] = html.unescape(val[1]) if val else ''
    for sel in re.findall(r'<select.*?</select>', page, re.S):
        opt = re.search(r'<option selected="selected" value="([^"]*)"', sel) or re.search(r'<option value="([^"]*)"', sel)
        out[re.search(r'name="([^"]*)"', sel)[1]] = html.unescape(opt[1]) if opt else ''
    return out


def game_data(base, activity):
    """賽程頁。114 年以前的網址帶 Activity_ID 沒有作用，要用下拉選單送出。"""
    if re.search(r'/CTSA_\d+/', base) and '/CTSA_115/' not in base:
        page, pick = get(f'{base}Game_Data.aspx'), 'ctl00$ContentPlaceHolder1$DD_Activity_ID'
        return get(f'{base}Game_Data.aspx', {**form(page), pick: activity, '__EVENTTARGET': pick})
    return get(f'{base}Game_Data.aspx?Activity_ID={activity}')


def schedule(base, activity, groups=(GROUP,)):
    """[(rsid, 'MM/DD', 項目)]"""
    page, out = game_data(base, activity), []
    for r in re.findall(r'<tr.*?</tr>', page, re.S):
        text, m = clean(r), re.search(r'rsid=(\d+)', r)
        d = re.search(r'\b(\d\d/\d\d)\b', text)
        if m and d and any(g in text for g in groups) and m[1] not in [x[0] for x in out]:
            name = re.search(r'男子組\S*\s+(.+?)\s+(?:計時決賽|預賽|決賽)', text)
            out.append((m[1], d[1], name[1] if name else text))
    return out


def results(base, activity, rsid):
    url = f'{base}default.aspx?rsid={rsid}&Activity_ID={activity}'
    page = get(url)
    rows, n = list(table(page)), 2
    while f"Page${n}'" in html.unescape(page):
        page = get(url, {**form(page), '__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${n}'})
        rows += table(page)
        n += 1
    if [int(r[0]) for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError(f'rsid {rsid} 分頁讀取不完整')
    return [{'team': r[5], 'name': r[6], 'time': r[7], 'split': r[8], 'rank': r[9],
             'status': r[10], 'heat': r[11], 'lane': r[12], 'note': r[13]} for r in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='https://ctsa.utk.com.tw/CTSA/public/race/')
    ap.add_argument('--activity', required=True)
    ap.add_argument('--title', default='', help='賽事名稱，顯示在頁面與推播')
    ap.add_argument('--out', required=True)
    ap.add_argument('--date', help='MM/DD，預設今天；all = 全部')
    ap.add_argument('--until', help='HH:MM 台灣時間')
    ap.add_argument('--max-minutes', type=int, default=335)
    ap.add_argument('--every', type=int, default=120)
    ap.add_argument('--on-change')
    ap.add_argument('--notify', action='store_true', help='用 Telegram 推播關注隊伍的新成績')
    a = ap.parse_args()

    out = Path(a.out)
    data = json.loads(out.read_text('utf8')) if out.exists() else {}
    if data.get('activity') != a.activity:
        data = {'activity': a.activity, 'events': {}}
    data['title'] = a.title
    start, events, planned = now(), [], None
    end = start
    if a.until:
        h, m = map(int, a.until.split(':'))
        end = min(start.replace(hour=h, minute=m, second=0), start + dt.timedelta(minutes=a.max_minutes))

    while True:
        before = json.dumps(data['events'], sort_keys=True)
        failed = 0
        try:
            if not planned or now() - planned > dt.timedelta(minutes=30):
                day = a.date or now().strftime('%m/%d')
                events, planned = [e for e in schedule(a.base, a.activity) if day in ('all', e[1])], now()
        except Exception as e:
            failed += 1
            print('賽程讀取失敗', e, file=sys.stderr)
        for rsid, day, name in events:
            try:
                rows = mark(results(a.base, a.activity, rsid), name)
                # 官網偶爾回空白頁，不要用空的蓋掉已有成績
                if rows or rsid not in data['events']:
                    data['events'][rsid] = {'date': day, 'name': name, 'rows': rows}
            except Exception as e:
                failed += 1
                print(rsid, name, '讀取失敗', e, file=sys.stderr)
        sent = notify(data) if a.notify else 0
        if sent or json.dumps(data['events'], sort_keys=True) != before:
            data['updated'] = now().isoformat(timespec='seconds')
            out.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), 'utf8')
            print(data['updated'], '有新內容', flush=True)
            if a.on_change:
                subprocess.run(a.on_change, shell=True, check=False)
        if now() + dt.timedelta(seconds=a.every) >= end:
            return 1 if failed and not a.until else 0
        time.sleep(a.every)


if __name__ == '__main__':
    sys.exit(main())
