# SPDX-License-Identifier: GPL-3.0-or-later
"""Globální klávesové zkratky (Windows): fungují, i když je aktivní jiná aplikace.

Používá RegisterHotKey – Windows pošle oknu Re-Master zprávu WM_HOTKEY, kterou zachytí nativní filtr událostí Qt.
Na jiných systémech se nic neregistruje (zkratky tam fungují jen jako běžné).
"""
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, Signal
from PySide6.QtGui import QKeySequence

WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000

_VK = {
    Qt.Key_Space: 0x20, Qt.Key_PageUp: 0x21, Qt.Key_PageDown: 0x22, Qt.Key_End: 0x23, Qt.Key_Home: 0x24,
    Qt.Key_Left: 0x25, Qt.Key_Up: 0x26, Qt.Key_Right: 0x27, Qt.Key_Down: 0x28, Qt.Key_Insert: 0x2D,
    Qt.Key_Delete: 0x2E, Qt.Key_Pause: 0x13, Qt.Key_Return: 0x0D, Qt.Key_Enter: 0x0D, Qt.Key_Tab: 0x09,
    Qt.Key_Backspace: 0x08, Qt.Key_Escape: 0x1B, Qt.Key_Print: 0x2C, Qt.Key_ScrollLock: 0x91,
    Qt.Key_MediaPlay: 0xB3, Qt.Key_MediaTogglePlayPause: 0xB3, Qt.Key_MediaStop: 0xB2,
    Qt.Key_MediaNext: 0xB0, Qt.Key_MediaPrevious: 0xB1,
}


def to_native(keytext):
    """Klávesa ve tvaru Qt ("Ctrl+Alt+R") → (modifikátory, virtuální klávesa) pro RegisterHotKey, nebo None."""
    if not keytext:
        return None
    seq = QKeySequence(keytext)
    if seq.isEmpty():
        return None
    comb = seq[0]
    k, m = comb.key(), comb.keyboardModifiers()
    if Qt.Key_A <= k <= Qt.Key_Z or Qt.Key_0 <= k <= Qt.Key_9:
        vk = int(k.value if hasattr(k, "value") else k)
    elif Qt.Key_F1 <= k <= Qt.Key_F24:
        vk = 0x70 + (int(k.value if hasattr(k, "value") else k) - int(Qt.Key_F1.value))
    else:
        vk = _VK.get(k)
    if vk is None:
        return None
    mods = MOD_NOREPEAT
    if m & Qt.ControlModifier:
        mods |= MOD_CONTROL
    if m & Qt.AltModifier:
        mods |= MOD_ALT
    if m & Qt.ShiftModifier:
        mods |= MOD_SHIFT
    if m & Qt.MetaModifier:
        mods |= MOD_WIN
    return mods, vk


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, etype, message):
        if etype in (b"windows_generic_MSG", "windows_generic_MSG", b"windows_dispatcher_MSG", "windows_dispatcher_MSG"):
            try:
                import ctypes.wintypes as wt
                msg = wt.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    name = self.owner._ids.get(int(msg.wParam))
                    if name:
                        self.owner.pressed.emit(name)
                        return True, 0
            except Exception:
                pass
        return False, 0


class GlobalHotkeys(QObject):
    """Registruje zkratky {název: klávesa}; při stisku kdekoli v systému vyšle pressed(název)."""
    pressed = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.win = window
        self._ids = {}          # id registrace → název akce
        self._filter = None
        if sys.platform == "win32":
            from PySide6.QtCore import QCoreApplication
            self._filter = _Filter(self)
            QCoreApplication.instance().installNativeEventFilter(self._filter)

    def set(self, keys):
        """Zaregistruje znovu všechny zkratky. Vrátí seznam (název, klávesa), které se nepodařilo zaregistrovat
        (klávesu už používá jiná aplikace, nebo ji nelze použít)."""
        self.clear()
        failed = []
        if sys.platform != "win32":
            return failed
        import ctypes
        hwnd = int(self.win.winId())
        for i, (name, k) in enumerate(keys.items(), start=0xB000):
            nat = to_native(k)
            if not k:
                continue
            if nat is None or not ctypes.windll.user32.RegisterHotKey(hwnd, i, nat[0], nat[1]):
                failed.append((name, k))
                continue
            self._ids[i] = name
        return failed

    def clear(self):
        if sys.platform == "win32" and self._ids:
            import ctypes
            hwnd = int(self.win.winId())
            for i in self._ids:
                ctypes.windll.user32.UnregisterHotKey(hwnd, i)
        self._ids = {}
