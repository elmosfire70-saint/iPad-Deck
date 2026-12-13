# USB로 받은 버튼 번호를 로컬 설정에 등록된 Windows 동작으로 변환한다.
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

import win32api
import win32con
import win32event
from pymobiledevice3.exceptions import ConnectionTerminatedError, NoDeviceConnectedError, PyMobileDevice3Exception
from pymobiledevice3.usbmux import select_device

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


async def run(evaluate, monitor, values, opening, detected):
    pages = json.loads((ROOT / 'buttons.json').read_text(encoding='utf-8'))
    buttons = []
    for entries in pages.values():
        for index, item in enumerate(entries):
            if item[2] != 'page':
                if item[2] == 'keys':
                    codes(item[3])
                buttons.append(item)
                entries[index] = [item[0], item[1], 'tap', len(buttons)-1]
    settings = {k: [*monitor.limits(k), v] for k, v in values.items()}
    js = (ROOT / 'deck.js').read_text(encoding='utf-8')
    args = json.dumps([pages, settings], ensure_ascii=False)
    if await evaluate(1, js + '.apply(null,' + args + ')') is not True:
        raise SystemExit('Reload about:blank')
    opening.reschedule(None)
    elapsed = asyncio.get_running_loop().time() - detected
    status(f'USB connected ({elapsed:.2f}s)')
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
                if len(feedback) == 3:
                    values[feedback[1]] = feedback[2]
            except (OSError, ValueError, win32api.error) as exc:
                print(exc, flush=True)
                feedback = ['적용 실패 · PC 확인']
            print(feedback, flush=True)
        else:
            await asyncio.sleep(0.07)


def status(message):
    line = f'{datetime.now().isoformat(" ", timespec="milliseconds")} {message}'
    (ROOT / 'deck-status.log').write_text(line, encoding='utf-8')
    print(line, flush=True)


async def wait_for_usb():
    # Windows에서는 이미 연결된 장치의 Listen 알림이 늦게 도착할 수 있다.
    absent = False
    while not await asyncio.wait_for(select_device(connection_type='USB'), 2):
        if not absent:
            status('Waiting: USB')
        absent = True
        await asyncio.sleep(0.5)
    return absent


async def serve():
    monitor = Monitor()
    values = monitor.start.copy()
    previous = None
    detected = None
    clock = asyncio.get_running_loop().time
    try:
        while True:
            opening = None
            try:
                if detected is None:
                    newly_attached = await wait_for_usb()
                    detected = clock()
                    previous = None
                    status('USB detected')
                    if newly_attached:
                        # 케이블을 꽂은 직후 Apple 서비스가 준비될 시간을 준다.
                        await asyncio.sleep(2)
                async with asyncio.timeout(6) as opening:
                    async def ready(evaluate):
                        nonlocal previous
                        previous = None
                        await run(evaluate, monitor, values, opening, detected)

                    await connect(ready)
            except (OSError, EOFError, PyMobileDevice3Exception, SystemExit) as exc:
                if isinstance(exc, (ConnectionError, EOFError, NoDeviceConnectedError, ConnectionTerminatedError)) or (
                    opening is not None and opening.when() is None
                ):
                    detected = None
                reason = str(exc) if isinstance(exc, SystemExit) else type(exc).__name__
                if reason != previous:
                    status(f'Waiting: {reason}')
                    previous = reason
            await asyncio.sleep(0.5)
    finally:
        monitor.close()


if __name__ == '__main__':
    mutex = win32event.CreateMutex(None, False, r'Local\iPadDeck-USB')
    if win32api.GetLastError() != 183:
        asyncio.run(serve())
