"""Telegram 推播。環境變數：TELEGRAM_BOT_TOKEN（放 GitHub Secrets），
TELEGRAM_WATCH（選填，逗號分隔的隊名或姓名，預設 大里假期）。
收訊對象由 python3 live/telegram.py 配對：找出對機器人按過 Start 的人，用 token 當密碼加密後
存成 data/chat.enc（repo 是公開的，不能存明碼），再送一則測試訊息。"""
import json
import os
import subprocess
import sys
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
        print('Telegram 失敗，HTTP', e.code, file=sys.stderr)
    except (OSError, ValueError) as e:
        print('Telegram 失敗', type(e).__name__, file=sys.stderr)
    return None


def chat_id():
    if not os.path.exists(CHAT):
        return None
    r = subprocess.run([*CRYPT, '-d', '-in', CHAT], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def send(text):
    chat = chat_id() if os.environ.get('TELEGRAM_BOT_TOKEN') else None
    if not chat:
        print('Telegram 還沒設定好，略過推播', file=sys.stderr)
        return False
    return call('sendMessage', chat_id=chat, text=text, disable_web_page_preview=True) is not None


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


def line(r):
    who = f"{r['name'] or '接力'}（{r['team']}）"
    if not r['time']:
        return f"・{who} {r['status']}" + (f"：{r['note']}" if r['note'] else '')
    s = f"・{who} {r['time']}" + (f" 目前第 {r['rank']} 名" if r['rank'] else '')
    if len(r['split'].split()) > 1 or (r['split'] and not r['split'].startswith('50M:' + r['time'].lstrip('0:'))):
        s += f"\n　分段 {r['split']}"
    return s


def notify(data):
    """推播關注對象的新成績或更正；成功送出才記到 data['sent']。回傳送出的則數。"""
    sent, watch, count = data.setdefault('sent', {}), watched(), 0
    for rsid, e in data['events'].items():
        new = {}
        for r in e['rows']:
            if not any(w in r['team'] or w in r['name'] for w in watch):
                continue
            state = r['time'] or (r['status'] if r['status'] in FINAL else '')
            key = f"{rsid}|{r['team']}|{r['heat']}|{r['lane']}"
            if state and sent.get(key) != state:
                new[key] = (state, r)
        items = list(new.items())
        for i in range(0, len(items), 20):
            part = items[i:i + 20]
            rows = [line(r) + ('（更正）' if k in sent else '') for k, (_, r) in part]
            if send(f"🏊 10歲以下男子 {e['name']}\n" + '\n'.join(rows)):
                sent.update({k: s for k, (s, _) in part})
                count += 1
    return count


if __name__ == '__main__':
    problem = pair()
    if problem:
        sys.exit(problem)
    sys.exit(0 if send('✅ 游泳成績推播測試成功。比賽時，關注的選手一有成績就會傳到這裡。') else 1)
