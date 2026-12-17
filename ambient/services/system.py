"""System monitor: psutil + optional NVML GPU metrics + battery/network."""
from __future__ import annotations

import threading
import time

import psutil


class SystemMonitor:
    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        self.cpu_usage = 0.0
        self.cpu_temp = 0.0
        self.ram_usage = 0.0
        self.ram_used = 0.0
        self.ram_total = 0.0
        self.disk_usage = 0.0
        self.disk_free = 0.0
        self.gpu_usage = 0.0
        self.gpu_temp = 0.0
        self.gpu_vram = 0.0
        self.net_down = 0.0
        self.net_up = 0.0
        self.battery = None
        self.fps = 0.0
        self._running = True
        self._nvidia = self._try_nvidia()
        self._last_net = psutil.net_io_counters()
        self._last_time = time.monotonic()
        self._fps_frames = 0
        self._fps_time = time.monotonic()
        threading.Thread(target=self._loop, daemon=True).start()

    @staticmethod
    def instance() -> "SystemMonitor":
        with SystemMonitor._lock:
            if SystemMonitor._instance is None:
                SystemMonitor._instance = SystemMonitor()
            return SystemMonitor._instance

    @staticmethod
    def _try_nvidia():
        try:
            from ctypes import CDLL, c_int, byref, c_float
            nvml = CDLL("nvml.dll")
            nvml.nvmlInit()
            nvml.nvmlDeviceGetHandleByIndex_v2.argtypes = [c_int]
            nvml.nvmlDeviceGetHandleByIndex_v2.restype = c_int
            nvml.nvmlDeviceGetUtilizationRates.argtypes = []
            return nvml
        except Exception:
            return None

    def _gpu_poll(self):
        if not self._nvidia:
            return
        try:
            nvml = self._nvidia
            handle = ctypes.c_void_p()
            nvml.nvmlDeviceGetHandleByIndex_v2(0, byref(handle))
            util = ctypes.c_uint()
            mem = ctypes.c_uint()
            temp = ctypes.c_uint()
            nvml.nvmlDeviceGetUtilizationRates(handle, byref(util))
            self.gpu_usage = util.value / 100.0
            nvml.nvmlDeviceGetTemperature(handle, 0, byref(temp))
            self.gpu_temp = float(temp.value)
            nvml.nvmlDeviceGetMemoryInfo(handle, byref(mem))
            self.gpu_vram = mem.value / (1024 ** 3)
        except Exception:
            pass

    def _loop(self):
        import ctypes
        while self._running:
            try:
                self.cpu_usage = psutil.cpu_percent(interval=0) / 100.0
                try:
                    temps = psutil.sensors_temperatures()
                    for key in ("coretemp", "cpu_thermal", "acpitz"):
                        if key in temps and temps[key]:
                            self.cpu_temp = temps[key][0].current
                            break
                except Exception:
                    pass
                vm = psutil.virtual_memory()
                self.ram_usage = vm.percent / 100.0
                self.ram_used = (vm.used - vm.cached) / (1024 ** 3) if hasattr(vm, "cached") else vm.used / (1024 ** 3)
                self.ram_total = vm.total / (1024 ** 3)
                du = psutil.disk_usage("/")
                self.disk_usage = du.percent / 100.0
                self.disk_free = du.free / (1024 ** 3)
                self._gpu_poll()
                try:
                    self.battery = psutil.sensors_battery().percent if psutil.sensors_battery() else None
                except Exception:
                    self.battery = None
                now = time.monotonic()
                net = psutil.net_io_counters()
                dt = max(0.001, now - self._last_time)
                self.net_down = max(0, (net.bytes_recv - self._last_net.bytes_recv)) / dt / 1048576
                self.net_up = max(0, (net.bytes_sent - self._last_net.bytes_sent)) / dt / 1048576
                self._last_net = net
                self._last_time = now
            except Exception:
                pass
            time.sleep(1.0)

    def stop(self):
        self._running = False


def history_reader():
    """Generator of (label, usage) for sparklines: CPU, RAM, GPU, NET."""
    m = SystemMonitor.instance()
    while True:
        yield ("CPU", m.cpu_usage)
        yield ("RAM", m.ram_usage)
        yield ("GPU", m.gpu_usage)
        yield ("NET", min(1.0, (m.net_down + m.net_up) / 50.0))
