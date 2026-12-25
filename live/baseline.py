"""建立賽前最佳成績 live/baseline.json，讓推播可以比較進步幾秒。比賽開始前跑，賽中不要重跑。

用法：python3 live/baseline.py --cache 資料夾 [CTSA_115:178 CTSA:182 ...]
  賽事寫成「官網路徑:Activity_ID」，不給就用 114、115 年所有長池賽事與 116 年南區、北區(1)。抓過的項目存在 cache，可分批、可續跑。
來源：官網的 10 歲以下與國小中、低年級男子成績，加上 APP（index.html 的 P、OX、議長盃接力 R）。不含冬季短水道（短池）；113 年官網查不到成績。
"""
import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fetch
from telegram import seconds

HERE = Path(__file__).parent
GROUPS = ('10及以下歲級男子', '國小中年級男子', '國小低年級男子')
EVENTS = ['50公尺自由式', '50公尺蛙式', '50公尺仰式', '50公尺蝶式', '100公尺自由式', '100公尺仰式', '200公尺自由式', '200公尺混合式']
RELAY = ['4×50公尺自由式接力', '4×50公尺混合式接力']
DEFAULT = [f'CTSA_114:{i}' for i in range(151, 164)] + [f'CTSA_115:{i}' for i in range(166, 179)] + ['CTSA:182', 'CTSA:183', 'CTSA:184']


def app(name):
    page = (HERE.parent / 'index.html').read_text('utf8')
    return json.loads(re.search(r'^var ' + name + r'=(\[.*\]);?\s*$', page, re.M)[1])


def title(base, activity):
    page = fetch.game_data(base, activity)
    name = re.search(r'<option selected="selected" value="' + activity + r'">([^<]*)', page)[1]
    if '短水道' in name:
        raise SystemExit(f'{name} 是短池，不能當比較基準')
    return re.sub(r'游泳錦標賽|全國|暨美津濃', '', name)


def load(cache, meet):
    path, activity = meet.split(':')
    base, done = f'https://ctsa.utk.com.tw/{path}/public/race/', cache / f'{path}_{activity}.json'
    if done.exists():
        return json.loads(done.read_text('utf8'))
    data = {'title': title(base, activity), 'events': []}
    events = fetch.schedule(base, activity, GROUPS)
    for rsid, _, event in events:
        one = cache / f'{path}_{activity}_{rsid}.json'
        if not one.exists():
            one.write_text(json.dumps(fetch.results(base, activity, rsid), ensure_ascii=False), 'utf8')
        data['events'].append([event, json.loads(one.read_text('utf8'))])
    done.write_text(json.dumps(data, ensure_ascii=False), 'utf8')
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache', required=True, type=Path)
    ap.add_argument('meets', nargs='*', default=DEFAULT)
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    best = {}  # (項目, 姓名, 隊伍) → (秒數, 賽事)；接力的姓名是空字串
    same = set(re.findall(r"'([^']+)':1", re.search(r'var SAMENAME=\{(.*?)\}', (HERE.parent / 'index.html').read_text('utf8'))[1]))

    def add(event, name, team, t, meet):
        if isinstance(t, (int, float)) and (t, meet) < best.get((event, name, team), (1e9, '')):
            best[event, name, team] = (t, meet)

    start = time.time()
    with ThreadPoolExecutor(4) as ex:
        for data in ex.map(lambda m: load(a.cache, m), a.meets):
            for event, rows in data['events']:
                teams = {}
                for r in rows:
                    relay = '接力' in event
                    add(event, '' if relay else r['name'], r['team'], seconds(r['time']), data['title'])
                    if not relay:
                        teams.setdefault(r['name'], set()).add(r['team'])
                same |= {n for n, t in teams.items() if len(t) > 1}  # 同一項目出現兩個單位＝同名不同人
            print(data['title'], len(data['events']), f'{time.time() - start:.0f}s', flush=True)
    for x in app('P'):
        for event, s in zip(EVENTS, x[4]):
            add(event, x[0], x[1], s[3], '議長盃' if s[4] == '議長盃' else 'APP最佳')
    for o in app('OX'):
        for event, t in zip(EVENTS, o[4]):
            add(event, o[0], o[1], t, o[2])
    for r in app('R'):
        if r[0] in (0, 1):
            add(RELAY[r[0]], '', r[2], r[3], '議長盃')
    out = {'same': sorted(same), 'events': {}}
    for (event, name, team), (t, meet) in sorted(best.items()):
        out['events'].setdefault(event, {}).setdefault(name, []).append([team, round(t, 2), meet])
    (HERE / 'baseline.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), 'utf8')
    print({e: len(v) for e, v in out['events'].items()}, '同名', len(same))


if __name__ == '__main__':
    main()
