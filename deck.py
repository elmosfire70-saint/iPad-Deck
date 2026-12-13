# USB로 받은 버튼 번호를 로컬 설정에 등록된 Windows 동작으로 변환한다.
import asyncio
import json
import os
from pathlib import Path

import win32api
import win32con

from monitor import Monitor
from usb_test import connect

ROOT = Path(__file__).parent
KEYS = dict(CTRL=17, ALT=18, SHIFT=16, WIN=91, TAB=9, ESC=27, ENTER=13,
            MUTE=173, DOWNVOL=174, UPVOL=175, NEXT=176, PREV=177, PLAY=179)
KEYS.update({f'F{i}': 111 + i for i in range(1, 13)})


def codes(combo):
    result = []
    for key in combo.upper().split('+'):
        key = key.strip()
        if len(key) == 1 and key.isascii() and key.isalnum():
            result.append(ord(key))
        elif key in KEYS:
            result.append(KEYS[key])
        else:
            raise ValueError('단축키 설정 확인')
    return result


def action(kind, target):
    if kind == 'keys':
        pressed = []
        try:
            for key in codes(target):
                win32api.keybd_event(key, 0, 0, 0)
                pressed.append(key)
        finally:
            for key in reversed(pressed):
                win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)
    elif kind == 'app' and target.lower().endswith('.exe'):
        os.startfile(target)
    elif kind == 'web' and target.startswith(('https://', 'http://')):
        os.startfile(target)
    elif kind == 'folder':
        os.startfile(Path.home() / target)
    else:
        raise ValueError('버튼 설정 확인')


def dispatch(event, buttons, monitor):
    if not isinstance(event, list) or len(event) != 2:
        raise ValueError('입력 형식 오류')
    key, value = event
    if key == 'tap' and type(value) is int and 0 <= value < len(buttons):
        name, _, kind, target = buttons[value]
        action(kind, target)
        return [name]
    if key in ('brightness', 'gamma') and key in monitor.start:
        if value == 'reset':
            value = monitor.start[key]
        monitor.set(key, value)
        return ['적용됨', key, value]
    raise ValueError('잘못된 입력')


async def run(evaluate):
    pages = json.loads((ROOT / 'buttons.json').read_text(encoding='utf-8'))
    buttons = []
    for entries in pages.values():
        for index, item in enumerate(entries):
            if item[2] != 'page':
                if item[2] == 'keys':
                    codes(item[3])
                buttons.append(item)
                entries[index] = [item[0], item[1], 'tap', len(buttons)-1]
    monitor = Monitor()
    try:
        settings = {k: [*monitor.limits(k), v] for k, v in monitor.start.items()}
        js = (ROOT / 'deck.js').read_text(encoding='utf-8')
        args = json.dumps([pages, settings], ensure_ascii=False)
        if await evaluate(1, js + '.apply(null,' + args + ')') is not True:
            raise SystemExit('Reload about:blank')
        print('USB deck ready', settings, flush=True)
        seq, feedback = 2, []
        while True:
            expr = "location.href==='about:blank' && window.deckPoll(" + json.dumps(feedback) + ")"
            event = await evaluate(seq, expr)
            if not isinstance(event, list):
                raise SystemExit('Deck closed')
            seq += 1
            feedback = []
            if event:
                try:
                    feedback = dispatch(event, buttons, monitor)
                except (OSError, ValueError, win32api.error) as exc:
                    print(exc, flush=True)
                    feedback = ['적용 실패 · PC 확인']
                print(feedback, flush=True)
            else:
                await asyncio.sleep(0.07)
    finally:
        monitor.close()


if __name__ == '__main__':
    asyncio.run(connect(run))
