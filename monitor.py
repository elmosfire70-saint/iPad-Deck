# Windows 단일 모니터의 하드웨어 밝기와 시작 시점 기준 감마를 조절한다.
import ctypes as c
import time

import win32api
import win32gui

dx = c.windll.dxva2
gdi = c.windll.gdi32
Ramp = c.c_ushort * 768


class Physical(c.Structure):
    _fields_ = [('handle', c.c_void_p), ('description', c.c_wchar * 128)]


def curve(base, percent):
    # 각 채널의 기존 보정 곡선을 유지하며 중간 계조를 이동한다.
    return Ramp(*(base[offset + round(255 * (i / 255) ** (100 / percent))]
                  for offset in (0, 256, 512) for i in range(256)))


class Monitor:
    def __init__(self):
        self.start = {}
        self.handle = None
        monitors = win32api.EnumDisplayMonitors()
        if len(monitors) != 1:
            return
        h = c.c_void_p(int(monitors[0][0]))
        physical = Physical()
        if dx.GetPhysicalMonitorsFromHMONITOR(h, 1, c.byref(physical)):
            self.handle = c.c_void_p(physical.handle)
            self.low, self.high = c.c_ulong(), c.c_ulong()
            value = self.brightness()
            if value is not None and self.high.value > self.low.value:
                self.start['brightness'] = value
        self.base = self.gamma()
        if self.base and max(self.base) > 0:
            self.start['gamma'] = 100

    def close(self):
        if self.handle:
            dx.DestroyPhysicalMonitor(self.handle)

    def brightness(self):
        value = c.c_ulong()
        if dx.GetMonitorBrightness(self.handle, c.byref(self.low), c.byref(value), c.byref(self.high)):
            return value.value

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
            return self.low.value, self.high.value
        return 75, 135

    def set(self, key, value):
        if key not in self.start or type(value) is not int:
            raise ValueError('지원하지 않는 설정')
        low, high = self.limits(key)
        if not low <= value <= high:
            raise ValueError('조절 범위 초과')
        if key == 'brightness':
            if not dx.SetMonitorBrightness(self.handle, value):
                raise OSError('밝기 적용 실패')
            time.sleep(0.1)
            if self.brightness() != value:
                raise OSError('밝기 확인 실패')
        else:
            wanted = curve(self.base, value)
            got = self.gamma(wanted)
            if not got or max(abs(a-b) for a,b in zip(got, wanted)) > 512:
                raise OSError('감마 확인 실패')
