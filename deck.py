# USB로 받은 버튼 번호를 로컬 설정에 등록된 Windows 동작으로 변환한다.
import asyncio
import ctypes
import json
import os
import re
from datetime import datetime
from pathlib import Path

import win32api
import win32com.client
import win32con
import win32event
from pywintypes import com_error
from comtypes import COMError
from pycaw.pycaw import AudioSession, AudioUtilities, IAudioSessionControl2
from pycaw.constants import DEVICE_STATE, EDataFlow
from pymobiledevice3.exceptions import ConnectionTerminatedError, NoDeviceConnectedError, PyMobileDevice3Exception
from pymobiledevice3.usbmux import select_device

from layout import CONFIG, codes, prepare, read_layout
from monitor import Monitor
from usb_test import connect

ROOT = Path(__file__).parent
SPEAKER = '스피커(Sound BlasterX AE-5 Plus)'
muted_by_deck = set()


def speaker_volume(command, level=None):
    reply = 'level' if level is not None else 'volume'
    devices = AudioUtilities.GetAllDevices(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
    matches = [d for d in devices if d.FriendlyName == SPEAKER]
    if len(matches) != 1:
        raise OSError('PC 스피커 확인')
    # 광출력에서 마스터 음량이 반영되지 않아 인코딩 전 앱 믹서를 조절한다.
    sessions = matches[0].AudioSessionManager.GetSessionEnumerator()
    active, restore = {}, {}
    for i in range(sessions.GetCount()):
        ctl = sessions.GetSession(i).QueryInterface(IAudioSessionControl2)
        session = AudioSession(ctl)
        if not session.ProcessId:
            continue
        key = session.InstanceIdentifier
        if session.State == 1:
            active[key] = session.SimpleAudioVolume
        if key in muted_by_deck and session.SimpleAudioVolume.GetMute():
            restore[key] = session.SimpleAudioVolume
    muted_by_deck.intersection_update(restore)
    if command == 'MUTE' and restore:
        for key, volume in restore.items():
            volume.SetMute(False, None)
            muted_by_deck.remove(key)
        return ['음소거 해제']
    if not active:
        return ['재생 앱 없음'] if command == 'MUTE' else ['재생 앱 없음', reply, None]
    audible = {k: v for k, v in active.items() if not v.GetMute()}
    if command == 'MUTE':
        for key, volume in (audible or active).items():
            volume.SetMute(bool(audible), None)
            if audible:
                muted_by_deck.add(key)
        return ['앱 음소거' if audible else '음소거 해제']
    if not audible:
        return ['앱 음소거', reply, None]
    step = 5 if command == 'UPVOL' else -5
    levels = []
    for volume in audible.values():
        target = level if level is not None else round(volume.GetMasterVolume() * 100) + step
        volume.SetMasterVolume(max(0, min(100, target)) / 100, None)
        levels.append(round(volume.GetMasterVolume() * 100))
    return [f'앱 {max(levels)}%', reply, max(levels)]


def action(kind, target):
    if kind == 'keys':
        command = target.strip().upper()
        if command in ('UPVOL', 'DOWNVOL', 'MUTE'):
            return speaker_volume(command)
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
        folder = Path.home() / target
        if not folder.is_dir():
            raise ValueError('폴더를 찾을 수 없습니다.')
        os.startfile(folder)
    else:
        raise ValueError('버튼 설정 확인')


def dispatch(event, buttons, monitor):
    if not isinstance(event, list) or len(event) != 2:
        raise ValueError('입력 형식 오류')
    key, value = event
    if key == 'tap' and type(value) is int and 0 <= value < len(buttons):
        name, _, kind, target = buttons[value]
        return action(kind, target) or [name]
    if key == 'volume' and type(value) is int and 0 <= value <= 100 and any(
        b[2] == 'keys' and b[3].strip().upper() in ('UPVOL', 'DOWNVOL') for b in buttons
    ):
        return speaker_volume('SET', value)
    if key in ('brightness', 'gamma') and key in monitor.start:
        if value == 'reset':
            value = monitor.start[key]
        monitor.set(key, value)
        return ['적용됨', key, value]
    raise ValueError('잘못된 입력')


async def run(evaluate, monitor, values, opening, detected):
    seq, feedback = 1, []
    loaded = None
    js = (ROOT / 'deck.js').read_text(encoding='utf-8')
    while True:
        revision = CONFIG.stat().st_mtime_ns
        if revision != loaded:
            pages = read_layout(CONFIG)
            buttons = prepare(pages)
            settings = {k: [*monitor.limits(k), v] for k, v in values.items()}
            args = json.dumps([pages, settings, [b[2] for b in buttons]], ensure_ascii=False)
            if await evaluate(seq, js + '.apply(null,' + args + ')') is not True:
                raise SystemExit('Reload about:blank')
            if loaded is None:
                opening.reschedule(None)
                elapsed = asyncio.get_running_loop().time() - detected
                status(f'USB connected ({elapsed:.2f}s)')
            else:
                status('USB connected · layout updated')
            loaded = revision
            seq += 1
            feedback = []
        expr = "location.href==='about:blank' && window.deckPoll(" + json.dumps(feedback) + ")"
        event = await evaluate(seq, expr)
        if not isinstance(event, list):
            raise SystemExit('Deck closed')
        seq += 1
        feedback = []
        if event:
            try:
                feedback = dispatch(event, buttons, monitor)
            except (OSError, ValueError, win32api.error, COMError) as exc:
                print(exc, flush=True)
                feedback = ['적용 실패 · PC 확인']
                if event[0] in ('brightness', 'gamma') and event[0] in values:
                    feedback = ['적용 실패', event[0], values[event[0]]]
            print(feedback, flush=True)
        else:
            await asyncio.sleep(0.07)


def status(message):
    line = f'{datetime.now().isoformat(" ", timespec="milliseconds")} {message}'
    (ROOT / 'deck-status.log').write_text(line, encoding='utf-8')
    print(line, flush=True)


def restart_missing_ipad():
    # 관리자 권한으로 등록한 고정 장치 작업만 호출한다.
    scheduler = win32com.client.Dispatch('Schedule.Service')
    scheduler.Connect()
    task = scheduler.GetFolder('\\').GetTask('iPad Deck USB Recovery')
    actions = task.Definition.Actions
    action = actions.Item(1)
    match = re.fullmatch(r'"(USB\\VID_05AC&PID_12AB\\[A-Za-z0-9-]+)"',
                         action.Arguments)
    utility = Path(os.environ['ProgramFiles']) / 'iPadDeckUsbRecovery.exe'
    if not match or actions.Count != 1 or Path(action.Path) != utility:
        return False
    node = ctypes.c_ulong()
    if ctypes.windll.cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(node), match[1], 0) != 0:
        return False
    task.Run(None)
    return True


async def wait_for_usb(startup=False):
    # Windows에서는 이미 연결된 장치의 Listen 알림이 늦게 도착할 수 있다.
    misses = 0
    while True:
        try:
            if await asyncio.wait_for(select_device(connection_type='USB'), 2):
                return misses > 0
        except (OSError, EOFError, PyMobileDevice3Exception):
            if not startup:
                raise
            # Apple 서비스가 시작 중이면 빈 목록으로 판단하지 않는다.
            misses = 0
            await asyncio.sleep(1)
            continue
        misses += 1
        if misses == 1:
            status('Waiting: USB')
        if startup and misses == 31:
            startup = False
            try:
                if restart_missing_ipad():
                    status('USB recovery requested')
            except (com_error, OSError) as exc:
                status(f'Waiting: USB recovery unavailable ({type(exc).__name__})')
        await asyncio.sleep(0.5)


async def serve():
    monitor = Monitor()
    values = monitor.values
    previous = None
    detected = None
    startup = True
    clock = asyncio.get_running_loop().time
    while True:
        opening = None
        try:
            if detected is None:
                first_wait = startup
                startup = False
                newly_attached = await wait_for_usb(first_wait)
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
        except (OSError, ValueError, EOFError, PyMobileDevice3Exception, SystemExit) as exc:
            if isinstance(exc, (ConnectionError, EOFError, NoDeviceConnectedError, ConnectionTerminatedError)) or (
                opening is not None and opening.when() is None
            ):
                detected = None
            reason = str(exc) if isinstance(exc, SystemExit) else type(exc).__name__
            if reason != previous:
                status(f'Waiting: {reason}')
                previous = reason
        await asyncio.sleep(0.5)


if __name__ == '__main__':
    mutex = win32event.CreateMutex(None, False, r'Local\iPadDeck-USB')
    if win32api.GetLastError() != 183:
        asyncio.run(serve())
