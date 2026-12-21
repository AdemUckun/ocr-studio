"""One-frame GPU worker guarded by the existing local scheduler lease."""
import io
import json
import math
import subprocess
import uuid
from pathlib import Path
import numpy as np
import requests
from .messages import message

ROOT = Path(__file__).resolve().parent.parent
BASE = 'http://127.0.0.1:8765'

class Lease:
    def __init__(self, *, scheduler_url=BASE, resource='rtx3060', priority='arka_plan', hold_timeout=120):
        if not isinstance(scheduler_url, str) or not scheduler_url.startswith(('http://', 'https://')):
            raise ValueError(message('gpu.invalid_url'))
        if not isinstance(resource, str) or not resource.strip() or not isinstance(priority, str) or not priority.strip():
            raise ValueError(message('gpu.invalid_resource'))
        if isinstance(hold_timeout, bool) or not isinstance(hold_timeout, (int, float)) or not math.isfinite(hold_timeout) or hold_timeout <= 0:
            raise ValueError(message('gpu.invalid_hold'))
        self.base = scheduler_url.rstrip('/')
        self.resource, self.priority, self.hold_timeout = resource.strip(), priority.strip(), hold_timeout
        self.task = 'ocr-studio-' + uuid.uuid4().hex
        self.owner = 'ocr-studio-' + uuid.uuid4().hex
        self.session = requests.Session(); self.token = None; self.registered = False
    def post(self, action, **data):
        if self.token is None:
            r = self.session.get(self.base + '/api/session', timeout=3); r.raise_for_status(); self.token = r.json()['csrf_token']
        data.update(task_id=self.task, owner_id=self.owner)
        r = self.session.post(self.base + '/api/tasks/' + action, json=data, headers={'Origin':self.base, 'X-CSRF-Token':self.token}, timeout=3)
        r.raise_for_status(); return r.json()
    def acquire(self):
        result = self.post('acquire', project='ocr-studio', resource=self.resource, priority=self.priority, hold_timeout_seconds=self.hold_timeout)
        self.registered = True
        if result.get('status') != 'running': raise RuntimeError(message('gpu.busy'))
    def heartbeat(self):
        result = self.post('heartbeat')
        if result.get('status') != 'running' or result.get('preempt_requested'): raise RuntimeError(message('gpu.preempted'))
    def release(self):
        if self.registered:
            self.post('release', message=message('gpu.finished'))
            self.registered = False

def recognize_gpu(image, lang, det_dir='', rec_dir='', *, scheduler_url=BASE, resource='rtx3060', priority='arka_plan', hold_timeout=120, heartbeat_interval=5):
    if isinstance(hold_timeout, bool) or not isinstance(hold_timeout, (int, float)) or not math.isfinite(hold_timeout) or hold_timeout <= 0:
        raise ValueError(message('gpu.invalid_hold'))
    if isinstance(heartbeat_interval, bool) or not isinstance(heartbeat_interval, (int, float)) or not math.isfinite(heartbeat_interval) or heartbeat_interval <= 0 or heartbeat_interval >= hold_timeout:
        raise ValueError(message('gpu.invalid_heartbeat'))
    for directory in (det_dir, rec_dir):
        if directory and not (Path(directory) / 'inference.yml').is_file():
            raise ValueError(message('ocr.invalid_paddle_directory', directory=directory))
    python = ROOT / '.venv-gpu' / 'bin' / 'python'
    if not python.exists(): raise RuntimeError(message('gpu.environment_missing'))
    lease = Lease(scheduler_url=scheduler_url, resource=resource, priority=priority, hold_timeout=hold_timeout); process = None
    try:
        lease.acquire()
        data = io.BytesIO(); np.save(data, image, allow_pickle=False)
        process = subprocess.Popen([str(python), '-m', 'ocr_studio.gpu_child', lang, det_dir, rec_dir], cwd=ROOT,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        first = True
        while True:
            try:
                out, err = process.communicate(input=data.getvalue() if first else None, timeout=heartbeat_interval)
                break
            except subprocess.TimeoutExpired:
                first = False; lease.heartbeat()
        if process.returncode: raise RuntimeError(message('gpu.ocr_error', error=err.decode(errors='replace')[-1000:]))
        return json.loads(out.decode().split('OCR_STUDIO_RESULT=', 1)[1].strip())
    finally:
        if process and process.poll() is None:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
        lease.release()
