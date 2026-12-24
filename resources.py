"""One shared sampler for all dashboard windows, independent of model loading."""
from collections import deque
import ctypes as c
import os
from pathlib import Path
import time
import psutil


class Memory(c.Structure):
    _fields_ = [('version',c.c_uint)] + [(field,c.c_ulonglong) for field in ('total','reserved','free','used')]


class Utilization(c.Structure):
    _fields_ = [('gpu', c.c_uint), ('memory', c.c_uint)]


class Nvidia:
    def __init__(self):
        self.nv = c.CDLL(str(Path(os.environ['SystemRoot'])/'System32'/'nvml.dll'))
        if self.nv.nvmlInit_v2():
            raise OSError('NVML initialization failed')

    def read(self):
        handle = c.c_void_p()
        if self.nv.nvmlDeviceGetHandleByIndex_v2(0, c.byref(handle)):
            return {}
        mem, util = Memory(), Utilization()
        data = {}
        mem.version = c.sizeof(mem) | (2 << 24)
        if not self.nv.nvmlDeviceGetMemoryInfo_v2(handle,c.byref(mem)):
            data.update(vram=mem.used, vramTotal=mem.total, vramFree=mem.free,vramReserved=mem.reserved)
        if not self.nv.nvmlDeviceGetUtilizationRates(handle,c.byref(util)):
            data['gpu'] = util.gpu
        return data


latest = {}


def monitor_resources():
    global latest
    history = deque()
    gpu = None
    psutil.cpu_percent()
    while True:
        start = time.monotonic()
        mem = psutil.virtual_memory()
        data = dict(ram=mem.total-mem.available, ramTotal=mem.total, ramFree=mem.available,
                    cpu=psutil.cpu_percent(), timestamp=time.time())
        try:
            if gpu is None:
                gpu = Nvidia()
            data.update(gpu.read())
        except (AttributeError, KeyError, OSError):
            pass  # Continue showing system metrics when NVIDIA telemetry is unavailable.
        history.append(data)
        while history[0]['timestamp'] < data['timestamp']-60:
            history.popleft()
        peaks = {k:max((s[k] for s in history if k in s),default=None)
                 for k in ('ram','vram','cpu','gpu')}
        latest = dict(data,peak=peaks)
        time.sleep(max(.1,1-(time.monotonic()-start)))

