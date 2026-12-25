"""Telegram 推播。環境變數：TELEGRAM_BOT_TOKEN（放 GitHub Secrets），
TELEGRAM_WATCH（選填，逗號分隔的隊名或姓名，預設 大里假期），
TELEGRAM_TOP（選填，例如 8：不看關注名單，改成每個項目比完後推前 8 名）。
收訊對象由 python3 live/telegram.py 配對：找出對機器人按過 Start 的人，用 token 當密碼加密後
存成 data/chat.enc（repo 是公開的，不能存明碼），再送一則測試訊息。"""
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

FINAL = ('違規', '逾時', '請假', '棄權', '失格', '未到')


CHAT = 'data/chat.enc'
CRYPT = ['openssl', 'enc', '-aes-256-cbc', '-pbkdf2', '-a', '-A', '-pass', 'env:TELEGRAM_BOT_TOKEN']


def call(method, **body):
    """呼叫 Bot API；失敗回傳 None。不印出網址，網址內含 token。"""
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{method}"
    req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)['result']
    except urllib.error.HTTPError as e:
        print('Telegram 失敗', method, e.code, e.read()[:300].decode('utf8', 'replace'), file=sys.stderr)
    except (OSError, ValueError) as e:
        print('Telegram 失敗', type(e).__name__, file=sys.stderr)
    return None


def chat_id():
    if not os.path.exists(CHAT):
        return None
    r = subprocess.run([*CRYPT, '-d', '-in', CHAT], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def send(text):
    """text 只用 <p>、<br>、<b>、<footer>。Telegram 沒有字級設定，但 rich message 的 footer 會用小字顯示；
    對方不收 rich message 時改用一般訊息，小字的部分放進引用區塊。"""
    chat = chat_id() if os.environ.get('TELEGRAM_BOT_TOKEN') else None
    if not chat:
        print('Telegram 還沒設定好，略過推播', file=sys.stderr)
        return False
    if call('sendRichMessage', chat_id=chat, rich_message={'html': text, 'skip_entity_detection': True}):
        return True
    for a, b in (('<br>', '\n'), ('<p>', ''), ('</p>', '\n'), ('<footer>', '<blockquote>'), ('</footer>', '</blockquote>\n')):
        text = text.replace(a, b)
    return call('sendMessage', chat_id=chat, text=text, parse_mode='HTML', disable_web_page_preview=True) is not None


def pair():
    """回傳錯誤說明；成功回傳 None。"""
    if not os.environ.get('TELEGRAM_BOT_TOKEN'):
        return '還沒有設定 Secret TELEGRAM_BOT_TOKEN'
    if chat_id():
        return None
    updates = call('getUpdates', allowed_updates=['message'])
    if updates is None:
        return '無法連到機器人，請確認 token 正確'
    chats = {u['message']['chat']['id'] for u in updates
             if u.get('message', {}).get('chat', {}).get('type') == 'private'}
    if len(chats) != 1:
        return '找不到按過 Start 的人，請再按一次' if not chats else '有兩人以上按過 Start，無法判斷要傳給誰'
    subprocess.run([*CRYPT, '-out', CHAT], input=str(chats.pop()), text=True, check=True)
    return None


def watched():
    return [w.strip() for w in (os.environ.get('TELEGRAM_WATCH') or '大里假期').split(',') if w.strip()]


def seconds(s):
    m = re.fullmatch(r'(?:(\d+):)?(\d+(?:\.\d+)?)', s or '')
    return int(m[1] or 0) * 60 + float(m[2]) if m else None


def show(t):
    return f'{t:.2f}' if t < 60 else f'{int(t // 60)}:{t % 60:05.2f}'


def distance(event):
    m = re.search(r'(?:(\d+)\s*[×xX]\s*)?(\d+)公尺', event)
    return int(m[1] or 1) * int(m[2]) if m else 0


def cumulative(r, total):
    """官網「50M:38.81 100M:1:18.36」轉成 {50: 38.81}，不含終點，也略過不合理的數字。"""
    end, out, last = seconds(r['time']), {}, 0
    for d, s in re.findall(r'(\d+)M:([\d:.]+)', r['split']):
        t = seconds(s)
        if t and int(d) < total and last < t < (end or 1e9):
            out[int(d)] = last = t
    return out


# 每 50 公尺佔總成績的比例，取自 115 年中區(2) 10 歲以下男子完整分段的中位數，用來推算官網缺的分段
RATIO = {
    '100公尺自由式': (.473, .527), '100公尺仰式': (.489, .511),
    '100公尺蛙式': (.475, .525), '100公尺蝶式': (.455, .545),
    '200公尺自由式': (.228, .260, .264, .247), '200公尺混合式': (.230, .258, .292, .221),
    '4×50公尺自由式接力': (.251, .249, .257, .243), '4×50公尺混合式接力': (.258, .280, .245, .217),
}


def laps(r, event):
    """每 50 公尺分段文字。官網缺的依 RATIO 分配已知的時間，前面加「約」。"""
    total, ratio = distance(event), RATIO.get(event)
    marks, end = cumulative(r, total), seconds(r['time'])
    if end and total >= 100:
        marks = {**marks, total: end}
    if not ratio or not marks:
        return ''
    names, relay = r['name'].split(), '接力' in event
    styles = ('仰蛙蝶自' if relay else '蝶仰蛙自') if '混合' in event else ''
    out, d0, t0 = [], 0, 0
    for d, t in marks.items():
        idx = range(d0 // 50, d // 50)
        whole, left = sum(ratio[i] for i in idx), t - t0
        for i in idx:
            # 最後一段用減的，各段加總才會等於已知時間
            lap = left if i == idx[-1] else round((t - t0) * ratio[i] / whole, 2)
            left -= lap
            if relay and len(names) == 4:
                label = names[i] + (f'({styles[i]})' if styles else '')
            elif styles:
                label = styles[i]
            else:
                label = ''  # 自由式、仰式等依序每 50 公尺，不用標
            out.append(f"{label} {'約' if len(idx) > 1 else ''}{show(lap)}".strip())
        d0, t0 = d, t
    return f"<footer>分段 {html.escape('｜'.join(out))}</footer>"


def versus(r):
    return f"<br>{html.escape(r['vs'])}" if r.get('vs') else ''


def person(r):
    return f"<b>{html.escape(r['name'] or '接力')}</b>（{html.escape(r['team'])}）"


def line(r, event, tag=''):
    if not r['time']:
        s = f"{person(r)} {r['status']}" + (f"：{html.escape(r['note'])}" if r['note'] else '')
    else:
        s = f"{person(r)} <b>{r['time']}</b>" + (f" 目前第 {r['rank']} 名" if r['rank'] else '')
    return f'<p>{s}{versus(r)}{tag}</p>{laps(r, event)}'


def notify(data):
    top = int(os.environ.get('TELEGRAM_TOP') or 0)
    return notify_top(data, top) if top else notify_watched(data)


QUIET = 15 * 60  # 有人狀態不明時，成績 15 分鐘沒變動就當作比完


def notify_top(data, top):
    """每個項目比完推一次前幾名。之後只有名次或成績更正，或官網補齊分段時才再推。"""
    sent, seen, count = data.setdefault('sent', {}), data.setdefault('seen', {}), 0
    for rsid, e in data['events'].items():
        timed = sorted((r for r in e['rows'] if seconds(r['time'])), key=lambda r: seconds(r['time']))
        if not timed:
            continue
        progress = [len(timed), sum(seconds(r['time']) for r in timed)]
        if seen.get(rsid, [None])[0] != progress:
            seen[rsid] = [progress, time.time()]
        waiting = any(not r['time'] and r['status'] not in FINAL for r in e['rows'])
        if waiting and time.time() - seen[rsid][1] < QUIET:
            continue
        for r in timed:
            r_rank = 1 + sum(seconds(x['time']) < seconds(r['time']) for x in timed)
            r['place'] = int(r['rank']) if r['rank'].isdigit() else r_rank
        best = sorted((r for r in timed if r['place'] <= top), key=lambda r: r['place'])
        total = distance(e['name'])
        full = total < 100 or all(len(cumulative(r, total)) == total // 50 - 1 for r in best)
        state = [[r['team'], r['name'], r['time'], r['place']] for r in best]
        for r in timed:
            del r['place']
        old = sent.get(f'top|{rsid}')
        if old and old[0] == state and (old[1] or not full):
            continue
        tag = '' if not old else '（更正）' if old[0] != state else '（官網分段已補上）'
        body = [f"<p>{'🥇🥈🥉'[s[3] - 1] if s[3] <= 3 else f'{s[3]}.'} {person(r)} <b>{r['time']}</b>"
                + versus(r) + '</p>' + laps(r, e['name']) for s, r in zip(state, best)]
        if send(f"<p>🏊 {html.escape(data.get('title', ''))} 10歲以下男子<br><b>{e['name']} 前 {top} 名{tag}</b></p>" + ''.join(body)):
            sent[f'top|{rsid}'] = [state, full]
            count += 1
    return count


def notify_watched(data):
    """推播關注對象的新成績、更正，以及較晚公布的分段；成功送出才記到 data['sent']。回傳送出的則數。"""
    sent, watch, count = data.setdefault('sent', {}), watched(), 0
    for rsid, e in data['events'].items():
        new = []
        for r in e['rows']:
            if not any(w in r['team'] or w in r['name'] for w in watch):
                continue
            state = r['time'] or (r['status'] if r['status'] in FINAL else '')
            if not state:
                continue
            key = f"{rsid}|{r['team']}|{r['heat']}|{r['lane']}"
            old, n = sent.get(key), len(cumulative(r, distance(e['name'])))
            if not old:
                tag = ''
            elif old[0] != state:
                tag = '<br>（成績更正）'
            elif n > old[1]:
                tag = '<br>（官網分段已補上）'
            else:
                continue
            new.append((key, [state, n], line(r, e['name'], tag)))
        for i in range(0, len(new), 15):
            part = new[i:i + 15]
            if send(f"<p>🏊 10歲以下男子 <b>{e['name']}</b></p>" + ''.join(x[2] for x in part)):
                sent.update({k: s for k, s, _ in part})
                count += 1
    return count


if __name__ == '__main__':
    problem = pair()
    if problem:
        sys.exit(problem)
    sys.exit(0 if send('<p>✅ 游泳成績推播測試成功。比賽時，關注的選手一有成績就會傳到這裡。</p>') else 1)
