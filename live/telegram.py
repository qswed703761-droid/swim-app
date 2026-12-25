"""Telegram 推播。環境變數：TELEGRAM_BOT_TOKEN、TELEGRAM_CHAT_ID（放 GitHub Secrets），
TELEGRAM_WATCH（選填，逗號分隔的隊名或姓名，預設 大里假期）。
直接執行 python3 live/telegram.py 會送一則測試訊息。"""
import json
import os
import sys
import urllib.error
import urllib.request

FINAL = ('違規', '逾時', '請假', '棄權', '失格', '未到')


def send(text):
    token, chat = os.environ.get('TELEGRAM_BOT_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not token or not chat:
        print('沒有設定 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID，略過推播', file=sys.stderr)
        return False
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{token}/sendMessage',
        json.dumps({'chat_id': chat, 'text': text, 'disable_web_page_preview': True}).encode(),
        {'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(req, timeout=20).close()
        return True
    except urllib.error.HTTPError as e:  # 不印出網址，網址內含 token
        print('Telegram 傳送失敗，HTTP', e.code, file=sys.stderr)
    except OSError as e:
        print('Telegram 傳送失敗', type(e).__name__, file=sys.stderr)
    return False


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
    sys.exit(0 if send('✅ 游泳成績推播測試成功。比賽時，關注的選手一有成績就會傳到這裡。') else 1)
