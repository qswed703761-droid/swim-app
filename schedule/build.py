"""抓中華泳協賽程與分組，估算每個項目的開始時間，寫成 data.json 給 schedule/index.html 用。

更新：python3 schedule/build.py
分組公布前（官網還沒有任何項目）用官方賽程表的項目順序，加上去年同一場的組數預估；
公布後重跑一次，就會自動換成正式分組，並帶出 10歲以下男子每位選手的組次、水道。

baseline.json 是官方三天賽程表的項目順序、去年各場的組數和去年中區的每組時間，賽季中不會變；
官方賽程表有改、或要重做才執行（約 10 分鐘，需要 pdftotext）：python3 schedule/build.py --baseline
"""
import datetime as dt
import html
import json
import re
import statistics
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
NOW = 'https://ctsa.utk.com.tw/CTSA/public/race/'
LAST = 'https://ctsa.utk.com.tw/CTSA_115/public/race/'
PDF = 'https://ctsa.utk.com.tw/CTSA_WEB/Upload/news/116/'
PROGRAMS = ['賽程表-116中區(1)-3天.pdf', '賽程表-116北區(1)-3天.pdf']  # 官方賽程表，兩份的項次相同
REFS = ['166', '177']  # 估每組時間用的成績：115年中區(1)、中區(2)
MEETS = [
    {'id': '181', 'name': '116年全國中區(1)', 'place': '臺中市北區國民運動中心',
     'days': ['2027-02-19', '2027-02-20', '2027-02-21'], 'last': '166', 'last_name': '115年全國中區(1)'},
    {'id': '182', 'name': '116年全國南區(1)', 'place': '高雄市立國際游泳池',
     'days': ['2027-01-09', '2027-01-10']},
    {'id': '183', 'name': '116年全國北區A(1)', 'place': '新北市永和區秀朗國民小學',
     'days': ['2027-01-24', '2027-01-25', '2027-01-26'], 'last': '168', 'last_name': '115年全國北區A(1)'},
    {'id': '184', 'name': '116年全國北區B(1)', 'place': '新北市永和區秀朗國民小學',
     'days': ['2027-01-27', '2027-01-28', '2027-01-29'], 'last': '169', 'last_name': '115年全國北區B(1)'},
]
START = 8 * 60 + 30  # 官方每天開賽時間
HEAT_GAP, EVENT_GAP = 20, 55  # 每組、每個項目之間的換場秒數（估計值）
OURS = '10及以下男'
GRID = 'ctl00$ContentPlaceHolder1$GridView1'


def get(url, data=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    for i in range(3):
        try:
            with urllib.request.urlopen(url, body, timeout=60) as r:
                return r.read().decode('utf8', 'replace')
        except OSError:
            if i == 2:
                raise


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', s))).strip()


def table(page):
    return [[clean(x) for x in re.findall(r'<td.*?</td>', r, re.S)] for r in re.findall(r'<tr.*?</tr>', page, re.S)]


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


def entries(url):
    """[(組, 道, 單位, 姓名, 成績)]，讀完所有分頁"""
    def rows(p):
        return [c for c in table(p) if len(c) == 14 and c[0].isdigit()]
    page = get(url)
    got, n = rows(page), 2
    while f"Page${n}'" in html.unescape(page):
        page = get(url, {**form(page), '__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${n}'})
        got += rows(page)
        n += 1
    if [int(c[0]) for c in got] != list(range(1, len(got) + 1)):
        raise ValueError(f'{url} 分頁讀取不完整')
    return [(int(c[11]), int(c[12]), c[5], c[6], c[7]) for c in got if c[11].isdigit() and c[12].isdigit()]


def events(base, activity):
    out = {}
    for r in re.findall(r'<tr.*?</tr>', get(f'{base}Game_Data.aspx?Activity_ID={activity}'), re.S):
        rsid = re.search(r'rsid=(\d+)', r)
        if not rsid or rsid[1] in out:
            continue
        c = [clean(x) for x in re.findall(r'<td.*?</td>', r, re.S)]
        m = re.match(r'(.+?)歲級(男|女)子組游泳 (.+?) (?:計時決賽|預賽|決賽)', c[2])
        if not m:
            raise ValueError(f'看不懂的項目：{c[2]}')
        out[rsid[1]] = {'no': int(c[0]), 'date': c[1][:5], 'age': re.sub(r'\s', '', m[1]), 'sex': m[2], 'item': m[3]}
    with ThreadPoolExecutor(4) as ex:
        found = ex.map(lambda i: entries(f'{base}default.aspx?rsid={i}&Activity_ID={activity}'), out)
        for e, rows in zip(out.values(), found):
            e['rows'], e['heats'] = rows, max((r[0] for r in rows), default=0)
    return joined(sorted((e for e in out.values() if e['heats']), key=lambda e: e['no']))


def joined(evs):
    """標出併組：run = 這個項目自己要花時間的組數。

    人數少時，官方會把相鄰項目的第 1 組併在同一趟游，各佔不同水道。沒併組的組一定從
    中間的 4、5 道排起，所以同距離泳式的相鄰項目水道不重疊、又有一組沒用到 4、5 道，就是併組。
    """
    group, last = [], None
    for e in evs:
        e['run'] = e['heats']
        lanes = {r[1] for r in e['rows'] if r[0] == 1}
        if last != (e['date'], e['item']):
            group, last = [], (e['date'], e['item'])
        if group and not any(lanes & g for g in group) and any(not g & {4, 5} for g in [*group, lanes]):
            e['run'] -= 1
            group.append(lanes)
        else:
            group = [lanes]
    return evs


def seconds(t):
    m = re.fullmatch(r'(?:(\d+):)?(\d+):(\d+\.\d+)', t)
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def keys(e):
    """找每組時間的順序：同年齡同性別、同性別、全部"""
    return [f'{e["age"]}|{e["sex"]}|{e["item"]}', f'{e["sex"]}|{e["item"]}', e['item']]


def program(name):
    """[[項次, 第幾天(0起), 年齡, 性別, 項目]]，讀官方賽程表 PDF；一列是「女項次 組別 項目 男項次」"""
    with urllib.request.urlopen(PDF + urllib.parse.quote(name), timeout=60) as r:
        text = subprocess.run(['pdftotext', '-layout', '-', '-'], input=r.read(), stdout=subprocess.PIPE, check=True).stdout.decode()
    out, day = [], None
    for line in text.splitlines():
        if m := re.search(r'第([一二三四])天', line):
            day = '一二三四'.index(m[1])
        elif m := re.match(r'\s*(\d+)\s+(\S.*?)歲級\s+(\S+)\s+(\d+)\s*$', line):
            age = re.sub(r'\s', '', m[2])
            out += [[int(m[1]), day, age, '女', m[3]], [int(m[4]), day, age, '男', m[3]]]
    out.sort()
    if [e[0] for e in out] != list(range(1, len(out) + 1)) or not out:
        raise ValueError(f'{name} 項次不連續')
    return out


def baseline():
    plans = [program(p) for p in PROGRAMS]
    if any(p != plans[0] for p in plans):
        raise ValueError('中區、北區的賽程表不同，要分開存')
    lasts = [m['last'] for m in MEETS if 'last' in m]
    refs, slow = {i: events(LAST, i) for i in dict.fromkeys(REFS + lasts)}, {}
    for e in (e for i in REFS for e in refs[i]):
        last = {}
        for heat, *_, t in e['rows']:
            if s := seconds(t):
                last[heat] = max(last.get(heat, 0), s)
        for k in keys(e):
            slow.setdefault(k, []).extend(last.values())
    write('baseline.json', {
        'times': {k: round(statistics.mean(v)) for k, v in slow.items() if v},  # 各組最慢選手的平均
        'program': plans[0],
        'heats': {i: heat_counts(refs[i]) for i in lasts}})


def heat_counts(evs):
    """{年齡|性別|項目: [組數, 自己要花時間的組數]}"""
    return {keys(e)[0]: [e['heats'], e['run']] for e in evs}


def planned(meet, base):
    """官方項目順序 + 去年組數。去年沒人報的項目列 0 組、不算時間。"""
    out = []
    for no, day, age, sex, item in base['program']:
        e = {'no': no, 'date': day, 'age': age, 'sex': sex, 'item': item}
        e['heats'], e['run'] = base['heats'][meet['last']].get(keys(e)[0], [0, 0])
        out.append(e)
    return out


def build(meet, base):
    evs = events(NOW, meet['id'])
    official = bool(evs)
    if not official and 'last' not in meet:
        raise ValueError(f'{meet["name"]} 官網沒有賽程')
    evs = evs or planned(meet, base)
    dates = sorted({e['date'] for e in evs})
    if len(dates) != len(meet['days']):
        raise ValueError(f'{meet["name"]} 天數不符：{dates}')
    clock, out = [START * 60] * len(dates), []
    for e in evs:
        d = dates.index(e['date'])
        sec = next(base['times'][k] for k in keys(e) if k in base['times'])
        row = [e['no'], d, e['age'], e['sex'], e['item'], e['heats'], sec, clock[d], e['run']]
        if official and e['age'] + e['sex'] == OURS:
            row.append([[h, lane, name, team] for h, lane, team, name, _ in sorted(e['rows'])])
        out.append(row)
        clock[d] += e['run'] * (sec + HEAT_GAP) + (EVENT_GAP if e['heats'] else 0)
    print(meet['name'], '正式分組' if official else '用去年組數預估', len(out), '項，每天結束約',
          [f'{int(c // 3600)}:{int(c % 3600 // 60):02}' for c in clock])
    return {'name': meet['name'], 'place': meet['place'], 'days': meet['days'],
            'guess': None if official else meet['last_name'], 'events': out}


def write(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', 'utf8')


def main():
    if '--baseline' in sys.argv:
        baseline()
    base = json.loads((HERE / 'baseline.json').read_text('utf8'))
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    write('data.json', {'updated': now.isoformat(timespec='minutes'), 'gap': HEAT_GAP,
                        'meets': [build(m, base) for m in MEETS]})


if __name__ == '__main__':
    main()
