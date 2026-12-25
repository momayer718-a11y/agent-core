"""Read only public availability. Never open a participant's panel or its receipt."""
import json
from pathlib import Path
import sys
import time


def main():
    if len(sys.argv) != 1:
        raise SystemExit(2)
    base = Path(__file__).resolve().parent
    for _ in range(60):
        state = json.loads((base/'queue.json').read_text())
        if state['pending'] or state['sealed'] == state['total']:
            break
        time.sleep(.25)
    print('sealed', state['sealed'], 'of', state['total'])
    if state['sealed'] == state['total']:
        print('COMPLETE', state['total'])
    elif not state['pending']:
        print('preparing, recheck same roster')
    for token, model, n in state['pending'][:12]:
        print(token, model, n)


if __name__ == '__main__':
    main()
