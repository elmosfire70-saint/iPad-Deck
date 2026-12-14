# Windows 단일 화면의 시작 시점 보정 곡선에 밝기와 감마를 함께 적용한다.
import ctypes as c

import win32api
import win32gui

gdi = c.windll.gdi32
Ramp = c.c_ushort * 768


def curve(base, percent, brightness=50):
    # 50은 원본, 0은 최대 출력의 60%다. 밝게 할 때는 흰색이 뭉개지지 않게 한다.
    amount = (brightness - 50) / 50
    result = Ramp()
    for i in range(256):
        x = (i / 255) ** (100 / percent)
        if amount > 0:
            x += 0.8 * amount * x * (1 - x)
        for offset in (0, 256, 512):
            v = base[offset + round(255 * x)]
            result[offset + i] = round(v * (1 + 0.4 * min(0, amount)))
    return result


class Monitor:
    def __init__(self):
        self.start = {}
        self.base = self.gamma() if len(win32api.EnumDisplayMonitors()) == 1 else None
        if self.base and max(self.base) > 0:
            self.start = {'brightness': 50, 'gamma': 100}
        self.values = self.start.copy()

    def gamma(self, ramp=None):
        dc = win32gui.GetDC(0)
        try:
            if ramp is not None and not gdi.SetDeviceGammaRamp(c.c_void_p(dc), ramp):
                raise OSError('감마 적용 실패')
            result = Ramp()
            if gdi.GetDeviceGammaRamp(c.c_void_p(dc), result):
                return result
        finally:
            win32gui.ReleaseDC(0, dc)

    def limits(self, key):
        if key == 'brightness':
            return 0, 100
        return 75, 135

    def set(self, key, value):
        if key not in self.start or type(value) is not int:
            raise ValueError('지원하지 않는 설정')
        low, high = self.limits(key)
        if not low <= value <= high:
            raise ValueError('조절 범위 초과')
        proposed = dict(self.values)
        proposed[key] = value
        wanted = curve(self.base, proposed['gamma'], proposed['brightness'])
        got = self.gamma(wanted)
        if not got or max(abs(a-b) for a,b in zip(got, wanted)) > 512:
            self.gamma(curve(self.base, self.values['gamma'], self.values['brightness']))
            raise OSError('화면 보정 확인 실패')
        self.values.update(proposed)
