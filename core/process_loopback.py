# SPDX-License-Identifier: GPL-3.0-or-later
"""Záznam zvuku jen jedné aplikace (process loopback, Windows 11 / build 20348+).

Využívá ActivateAudioInterfaceAsync s VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK –
stejný postup jako ukázka Microsoftu „Application Loopback Audio Capture“.
Zachytí se jen zvuk zadaného procesu a jeho podprocesů; video, upozornění
a jiné aplikace se do záznamu nedostanou.
"""
import sys
import threading
import time

import numpy as np

from .i18n import tr

MIN_BUILD = 20348


def supported():
    if sys.platform != "win32":
        return False
    try:
        return sys.getwindowsversion().build >= MIN_BUILD
    except Exception:
        return False


def spotify_root_pid():
    """PID hlavního procesu Spotify (ten, jehož rodič není Spotify)."""
    import psutil
    procs = [p for p in psutil.process_iter(["name", "ppid"])
             if (p.info.get("name") or "").lower() == "spotify.exe"]
    pids = {p.pid for p in procs}
    for p in procs:
        if p.info.get("ppid") not in pids:
            return p.pid
    return procs[0].pid if procs else None


if sys.platform == "win32":
    import ctypes
    from ctypes import (POINTER, Structure, byref, c_byte, c_int, c_long, c_longlong,
                        c_uint32, c_uint64, c_ulong, c_ushort, c_void_p, cast, string_at)
    from ctypes.wintypes import DWORD, HANDLE, LPCWSTR, WORD

    import comtypes
    from comtypes import COMMETHOD, COMObject, GUID, HRESULT, IUnknown

    class WAVEFORMATEX(Structure):
        _pack_ = 1
        _fields_ = [("wFormatTag", WORD), ("nChannels", WORD), ("nSamplesPerSec", DWORD),
                    ("nAvgBytesPerSec", DWORD), ("nBlockAlign", WORD), ("wBitsPerSample", WORD),
                    ("cbSize", WORD)]

    class IAudioCaptureClient(IUnknown):
        _iid_ = GUID("{C8ADBD64-E71E-48a0-A4DE-185C395CD317}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetBuffer",
                      (["out"], POINTER(POINTER(c_byte)), "data"),
                      (["out"], POINTER(c_uint32), "frames"),
                      (["out"], POINTER(DWORD), "flags"),
                      (["out"], POINTER(c_uint64), "devpos"),
                      (["out"], POINTER(c_uint64), "qpcpos")),
            COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32, "frames")),
            COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(c_uint32), "frames")),
        ]

    class IAudioClient(IUnknown):
        _iid_ = GUID("{1CB9AD4C-DBFA-4c32-B178-C2F568A703B2}")
        _methods_ = [
            COMMETHOD([], HRESULT, "Initialize", (["in"], c_int, "mode"), (["in"], DWORD, "flags"),
                      (["in"], c_longlong, "duration"), (["in"], c_longlong, "period"),
                      (["in"], POINTER(WAVEFORMATEX), "fmt"), (["in"], POINTER(GUID), "session")),
            COMMETHOD([], HRESULT, "GetBufferSize", (["out"], POINTER(c_uint32), "n")),
            COMMETHOD([], HRESULT, "GetStreamLatency", (["out"], POINTER(c_longlong), "lat")),
            COMMETHOD([], HRESULT, "GetCurrentPadding", (["out"], POINTER(c_uint32), "pad")),
            COMMETHOD([], HRESULT, "IsFormatSupported", (["in"], c_int, "mode"),
                      (["in"], POINTER(WAVEFORMATEX), "fmt"),
                      (["out"], POINTER(POINTER(WAVEFORMATEX)), "closest")),
            COMMETHOD([], HRESULT, "GetMixFormat", (["out"], POINTER(POINTER(WAVEFORMATEX)), "fmt")),
            COMMETHOD([], HRESULT, "GetDevicePeriod", (["out"], POINTER(c_longlong), "d"),
                      (["out"], POINTER(c_longlong), "m")),
            COMMETHOD([], HRESULT, "Start"),
            COMMETHOD([], HRESULT, "Stop"),
            COMMETHOD([], HRESULT, "Reset"),
            COMMETHOD([], HRESULT, "SetEventHandle", (["in"], HANDLE, "h")),
            COMMETHOD([], HRESULT, "GetService", (["in"], POINTER(GUID), "riid"),
                      (["out"], POINTER(POINTER(IUnknown)), "ppv")),
        ]

    class IActivateAudioInterfaceAsyncOperation(IUnknown):
        _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetActivateResult", (["out"], POINTER(c_long), "hr"),
                      (["out"], POINTER(POINTER(IUnknown)), "iface")),
        ]

    class IActivateAudioInterfaceCompletionHandler(IUnknown):
        _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
        _methods_ = [
            COMMETHOD([], HRESULT, "ActivateCompleted",
                      (["in"], POINTER(IActivateAudioInterfaceAsyncOperation), "op")),
        ]

    class IAgileObject(IUnknown):
        _iid_ = GUID("{94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90}")
        _methods_ = []

    class _Handler(COMObject):
        _com_interfaces_ = [IActivateAudioInterfaceCompletionHandler, IAgileObject]

        def __init__(self):
            super().__init__()
            self.done = threading.Event()
            self.client = None
            self.error = None

        def ActivateCompleted(self, op):
            try:
                hr, unk = op.GetActivateResult()
                if hr < 0:
                    self.error = f"aktivace selhala (HRESULT 0x{hr & 0xFFFFFFFF:08X})"
                else:
                    self.client = unk.QueryInterface(IAudioClient)
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
            finally:
                self.done.set()
            return 0

    class _BLOB(Structure):
        _fields_ = [("cbSize", c_ulong), ("pBlobData", c_void_p)]

    class _PROPVARIANT(Structure):
        _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort),
                    ("blob", _BLOB)]

    class _ACTIVATION_PARAMS(Structure):
        _fields_ = [("ActivationType", c_int), ("TargetProcessId", DWORD), ("ProcessLoopbackMode", c_int)]

    VT_BLOB = 65
    ACTIVATION_TYPE_PROCESS_LOOPBACK = 1
    INCLUDE_TARGET_PROCESS_TREE = 0
    LOOPBACK = 0x00020000
    AUTOCONVERTPCM = 0x80000000
    SRC_DEFAULT_QUALITY = 0x08000000
    BUFFERFLAGS_SILENT = 0x2


class ProcessLoopbackCapture:
    """Zachytává zvuk procesu `pid` (včetně podprocesů) ve formátu 44,1 kHz stereo."""
    RATE, CHANNELS = 44100, 2

    def __init__(self, pid, on_data, log=print):
        self.pid, self.on_data, self.log = pid, on_data, log
        self.stop_evt = threading.Event()
        self.ready = threading.Event()
        self.error = None
        self.thread = None

    def start(self, timeout=10):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self.ready.wait(timeout):
            raise RuntimeError("Záznam aplikace se nespustil (vypršel čas).")
        if self.error:
            raise RuntimeError(self.error)

    def stop(self):
        self.stop_evt.set()
        if self.thread:
            self.thread.join(timeout=5)

    def _activate(self):
        params = _ACTIVATION_PARAMS(ACTIVATION_TYPE_PROCESS_LOOPBACK, self.pid, INCLUDE_TARGET_PROCESS_TREE)
        pv = _PROPVARIANT()
        pv.vt = VT_BLOB
        pv.blob.cbSize = ctypes.sizeof(params)
        pv.blob.pBlobData = ctypes.addressof(params)
        handler = _Handler()
        h_ptr = handler.QueryInterface(IActivateAudioInterfaceCompletionHandler)
        op = c_void_p()
        fn = ctypes.windll.Mmdevapi.ActivateAudioInterfaceAsync
        fn.argtypes = [LPCWSTR, POINTER(GUID), c_void_p, c_void_p, POINTER(c_void_p)]
        fn.restype = c_long
        iid = IAudioClient._iid_
        hr = fn("VAD\\Process_Loopback", byref(iid), byref(pv), cast(h_ptr, c_void_p), byref(op))
        if hr < 0:
            raise RuntimeError(f"ActivateAudioInterfaceAsync selhalo (0x{hr & 0xFFFFFFFF:08X})")
        if not handler.done.wait(5):
            raise RuntimeError("Aktivace záznamu aplikace nedokončena.")
        if handler.error:
            raise RuntimeError(handler.error)
        self._keep = (params, pv, handler, h_ptr, op)
        return handler.client

    def _init_client(self):
        # Nejdřív 32bit float (bez ztráty), pokud ho systém nepřijme, 16bit PCM (jako ukázka Microsoftu).
        for tag, bits, dtype in ((3, 32, np.float32), (1, 16, np.int16)):
            client = self._activate()
            fmt = WAVEFORMATEX()
            fmt.wFormatTag, fmt.nChannels, fmt.nSamplesPerSec = tag, self.CHANNELS, self.RATE
            fmt.wBitsPerSample = bits
            fmt.nBlockAlign = self.CHANNELS * bits // 8
            fmt.nAvgBytesPerSec = self.RATE * fmt.nBlockAlign
            fmt.cbSize = 0
            try:
                client.Initialize(0, LOOPBACK | AUTOCONVERTPCM | SRC_DEFAULT_QUALITY,
                                  10_000_000, 0, byref(fmt), None)
                self.log(tr("Záznam jen ze Spotify: {rate} Hz, {fmt}", rate=self.RATE, fmt="32bit float" if tag == 3 else "16bit PCM"))
                return client, fmt.nBlockAlign, dtype
            except Exception as e:  # noqa: BLE001
                last = e
        raise RuntimeError(f"Nelze inicializovat záznam aplikace: {last}")

    def _run(self):
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except Exception:
            pass
        try:
            client, block, dtype = self._init_client()
            unk = client.GetService(byref(IAudioCaptureClient._iid_))
            cap = unk.QueryInterface(IAudioCaptureClient)
            client.Start()
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            self.ready.set()
            return
        self.ready.set()
        try:
            while not self.stop_evt.is_set():
                n = cap.GetNextPacketSize()
                if not n:
                    time.sleep(0.005)
                    continue
                data, frames, flags, _, _ = cap.GetBuffer()
                if frames:
                    if flags & BUFFERFLAGS_SILENT:
                        arr = np.zeros((frames, self.CHANNELS), np.float32)
                    else:
                        raw = np.frombuffer(string_at(data, frames * block), dtype=dtype)
                        arr = raw.reshape(-1, self.CHANNELS).astype(np.float32)
                        if dtype is np.int16:
                            arr /= 32768.0
                    self.on_data(arr)
                cap.ReleaseBuffer(frames)
        except Exception as e:  # noqa: BLE001
            self.log(tr("Chyba záznamu aplikace: {e}", e=e))
        finally:
            try:
                client.Stop()
            except Exception:
                pass
            comtypes.CoUninitialize()
