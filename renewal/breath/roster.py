"""Lab host sees seat availability and assignment, never the fields or responses."""
import json
from pathlib import Path
import sys
import time

if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit(2)
    q = Path(__file__).resolve().parent/'queue.json'
    for _ in range(40):
        status = json.loads(q.read_text())
        if status['pending'] or status['complete']:
            break
        time.sleep(.25)
    print('sealed', status['sealed'])
    if status['complete']:
        print('COMPLETE')
    elif not status['pending']:
        print('preparing, recheck same roster')
    else:
        for token, model, n in status['pending'][:10]:
            print(token, model, n)
