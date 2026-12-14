# Windows 파일 선택과 버튼 설정 저장을 로컬 편집 화면에 연결한다.
from datetime import datetime
from pathlib import Path

import webview
import win32api
import win32event
import win32gui

from layout import CONFIG, read_layout, write_layout

TITLE = 'iPad Deck 편집기'
JSON_FILES = ('iPad Deck (*.json)',)


class Editor:
    def load(self):
        self._original = read_layout(CONFIG)
        return self._original

    def save(self, pages):
        if read_layout(CONFIG) != self._original:
            raise ValueError('다른 곳에서 설정이 변경됐습니다. 백업 후 편집기를 다시 여세요.')
        write_layout(CONFIG, pages)
        self._original = pages

    def browse(self, kind):
        if kind == 'folder':
            files = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        else:
            files = self._window.create_file_dialog(webview.FileDialog.OPEN,
                                                    file_types=('프로그램 (*.exe)',))
        return files[0] if files else None

    def backup(self, pages):
        name = datetime.now().strftime('iPad Deck %Y-%m-%d %H%M%S.json')
        files = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name,
                                                file_types=JSON_FILES)
        if not files:
            return False
        path = Path(files[0])
        if path.suffix.lower() != '.json' or path.resolve() == CONFIG.resolve():
            raise ValueError('buttons.json과 다른 이름의 JSON 파일을 선택하세요.')
        write_layout(path, pages)
        return True

    def restore(self):
        files = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=JSON_FILES)
        return read_layout(Path(files[0])) if files else None

    def changed(self, dirty):
        self._window.confirm_close = dirty


def create_editor():
    api = Editor()
    html = Path(__file__).with_name('editor.html').read_text(encoding='utf-8')
    api._window = webview.create_window(
        TITLE, html=html, js_api=api, width=1260, height=800, min_size=(960, 610),
        background_color='#101318', text_select=True,
        localization={'global.quitConfirmation': '저장하지 않은 변경 사항을 버리고 닫을까요?'})
    return api._window


if __name__ == '__main__':
    mutex = win32event.CreateMutex(None, False, r'Local\iPadDeck-Editor')
    if win32api.GetLastError() == 183:
        hwnd = win32gui.FindWindow(None, TITLE)
        if hwnd:
            win32gui.ShowWindow(hwnd, 9)
            win32gui.SetForegroundWindow(hwnd)
    else:
        create_editor()
        webview.start(gui='edgechromium', icon=str(Path(__file__).with_name('editor.ico')))
