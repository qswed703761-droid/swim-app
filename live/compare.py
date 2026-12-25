"""拿賽前最佳成績 live/baseline.json 比較，替每筆成績加上 r['vs']（進步幾秒）。"""
import json
from pathlib import Path

from telegram import seconds, show

FILE = Path(__file__).parent / 'baseline.json'
BASE = json.loads(FILE.read_text('utf8')) if FILE.exists() else {}
ALIAS = {'廖宥皙': '廖宥晳', '黄建澄': '黃建澄'}
CITY = ('臺北市', '新北市', '桃園市', '臺中市', '臺南市', '高雄市', '臺灣')


def team_key(team):
    """同一隊在各賽事的寫法不同：台/臺、有沒有縣市、市立國小等字。"""
    t = team.replace('台', '臺')
    for w in CITY + ('臺北', '新北', '桃園', '臺中', '臺南', '高雄') if len(t) > 5 else ():
        if t.startswith(w):
            t = t[len(w):]
            break
    for w in ('私立', '市立', '縣立', '國立', '國民小學', '國小', '游泳俱樂部', '游泳隊', '泳隊', '游泳', '俱樂部'):
        t = t.replace(w, '')
    return t


def same_team(a, b):
    x, y = team_key(a), team_key(b)
    return min(len(x), len(y)) >= 2 and (x in y or y in x)


def previous(event, name, team, now):
    """回傳 ((秒數, 賽事), 說明)。同名又對不上單位的不比，避免比到別人的成績。"""
    name = ALIAS.get(name, name)
    old = BASE.get('events', {}).get(event, {}).get('' if '接力' in event else name, [])
    if '接力' in event:
        found = [o for o in old if team_key(o[0]) == team_key(team)]
    else:
        # 換隊的人照樣比；快太多或明顯變慢可能是同名不同人，已知同名的一定要單位相符
        found = [o for o in old if same_team(o[0], team)
                 or (name not in BASE['same'] and o[1] * .75 <= now <= o[1] * 1.08)]
        if old and not found:
            return None, '有同名選手，無法確認舊成績'
    if not found:
        return None, ''
    unit, t, meet = min(found, key=lambda o: o[1:])
    # 單位對不上時寫出當時的單位，讓看的人自己判斷是不是同一人
    return (t, meet if '接力' in event or same_team(unit, team) else f'{meet}，當時單位 {unit}'), ''


def mark(rows, event):
    for r in rows:
        r.pop('vs', None)
        now = seconds(r['time'])
        if not BASE or not now:
            continue
        old, why = previous(event, r['name'], r['team'], now)
        if not old:
            r['vs'] = why or '這項首筆長池成績'
            continue
        diff = round(old[0] - now, 2)
        word = f'進步 {diff:.2f} 秒' if diff > 0 else f'比最佳慢 {-diff:.2f} 秒' if diff < 0 else '平最佳'
        r['vs'] = f'{word}（{"本隊" if "接力" in event else ""}原 {show(old[0])}，{old[1]}）'
    return rows
