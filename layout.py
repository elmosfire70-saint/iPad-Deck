# 편집기와 USB 컨트롤러가 공유하는 버튼 설정을 검증하고 저장한다.
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

CONFIG = Path(__file__).with_name('buttons.json')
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


def validate(pages):
    if not isinstance(pages, dict) or '홈' not in pages or '화면 조절' in pages:
        raise ValueError('홈 메뉴가 필요하며 화면 조절은 예약된 이름입니다.')
    for page, entries in pages.items():
        if not page.strip() or page in ('__proto__', 'constructor', 'prototype') or len(page) > 24:
            raise ValueError('메뉴 이름을 확인하세요.')
        if not isinstance(entries, list) or len(entries) > 15:
            raise ValueError(f'{page} 메뉴에는 최대 15개까지 배치할 수 있습니다.')
        for i, item in enumerate(entries, 1):
            if item is None:
                continue
            prefix = f'{page} · {i}번'
            if not isinstance(item, list) or len(item) not in (4, 5) or not all(
                isinstance(v, str) and v.strip() and '\x00' not in v for v in item
            ):
                raise ValueError(f'{prefix} 이름, 아이콘, 실행 대상을 확인하세요.')
            name, icon, kind, target = item[:4]
            if len(name) > 24 or len(icon) > 8 or len(target) > 4096:
                raise ValueError(f'{prefix} 입력이 너무 깁니다.')
            if len(item) == 5 and not re.fullmatch('#[0-9a-fA-F]{6}', item[4]):
                raise ValueError(f'{prefix} 배경색을 확인하세요.')
            if kind == 'page':
                valid = target in pages or target == '화면 조절'
            elif kind == 'keys':
                valid = bool(codes(target))
            elif kind == 'web':
                url = urlsplit(target)
                valid = (target.startswith(('https://', 'http://')) and url.hostname
                         and not re.search(r'\s|\\', target) and url.port != 0)
            elif kind in ('app', 'folder'):
                path = Path(target)
                valid = not target.startswith(('\\', '/')) and ':' not in target[len(path.drive):]
                if kind == 'app':
                    valid = valid and path.suffix.lower() == '.exe'
            else:
                valid = False
            if not valid:
                raise ValueError(f'{prefix} 실행 대상을 확인하세요.')
    return pages


def read_layout(path):
    return validate(json.loads(path.read_text(encoding='utf-8-sig')))


def write_layout(path, pages):
    text = json.dumps(validate(pages), ensure_ascii=False, indent=2) + '\n'
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        tmp.write_text(text, encoding='utf-8')
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def prepare(pages):
    buttons = []
    for entries in pages.values():
        for index, item in enumerate(entries):
            if item and item[2] != 'page':
                buttons.append(item[:4])
                entries[index] = [*item[:2], 'tap', len(buttons)-1, *item[4:]]
    return buttons
