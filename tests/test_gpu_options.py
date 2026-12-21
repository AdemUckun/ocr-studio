import subprocess
import numpy as np
import pytest
from ocr_studio import gpu


def test_lease_passes_user_settings_and_correct_origin(monkeypatch):
    class Response:
        def __init__(self, data): self.data=data
        def raise_for_status(self): pass
        def json(self): return self.data
    sent=[]
    class Session:
        def get(self, url, timeout):
            sent.append(('get',url,timeout)); return Response({'csrf_token':'fake'})
        def post(self,url,json,headers,timeout):
            sent.append(('post',url,json.copy(),headers.copy(),timeout)); return Response({'status':'running'})
    monkeypatch.setattr(gpu.requests,'Session',Session)
    lease=gpu.Lease(scheduler_url='http://localhost:9000/',resource='GPU2',priority='urgent',hold_timeout=70)
    lease.acquire(); lease.release()
    assert sent[0][1]=='http://localhost:9000/api/session'
    assert sent[1][1]=='http://localhost:9000/api/tasks/acquire'
    assert sent[1][2]['resource']=='GPU2' and sent[1][2]['priority']=='urgent' and sent[1][2]['hold_timeout_seconds']==70
    assert sent[1][3]['Origin']=='http://localhost:9000'
    assert sent[2][1].endswith('/release')


def test_heartbeat_and_preemption_terminate_child_and_release(monkeypatch,tmp_path):
    python=tmp_path/'.venv-gpu'/'bin'/'python'; python.parent.mkdir(parents=True); python.touch()
    monkeypatch.setattr(gpu,'ROOT',tmp_path)
    calls=[]
    class Lease:
        def __init__(self,**kwargs): calls.append(('options',kwargs))
        def acquire(self): calls.append('acquire')
        def heartbeat(self): calls.append('heartbeat'); raise RuntimeError('preempted')
        def release(self): calls.append('release')
    class Child:
        def communicate(self,input=None,timeout=None):
            calls.append(('communicate',timeout)); raise subprocess.TimeoutExpired('child', timeout)
        def poll(self): return None
        def terminate(self): calls.append('terminate')
        def wait(self,timeout=None): calls.append('wait')
    monkeypatch.setattr(gpu,'Lease',Lease)
    monkeypatch.setattr(gpu.subprocess,'Popen',lambda *args,**kwargs: Child())
    with pytest.raises(RuntimeError,match='preempted'):
        gpu.recognize_gpu(np.zeros((2,2,3),dtype=np.uint8),'en',scheduler_url='http://host:80', resource='mygpu', priority='high', hold_timeout=60, heartbeat_interval=3)
    assert ('communicate',3) in calls
    assert calls[-3:] == ['terminate','wait','release']
    assert calls[0][1]['resource']=='mygpu'


@pytest.mark.parametrize('hold,heartbeat', [(30,30),(0,1),(120,0),(120,float('nan'))])
def test_invalid_intervals_rejected_before_start(hold,heartbeat):
    with pytest.raises(ValueError):
        gpu.recognize_gpu(np.zeros((1,1,3),dtype=np.uint8),'en',hold_timeout=hold,heartbeat_interval=heartbeat)
