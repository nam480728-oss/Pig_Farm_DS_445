"""HTTP + video pipeline tests with synthetic frames and mocked ML/business modules."""
import base64, hashlib, importlib.util, json, sys, tempfile, threading, time, types, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

spec=importlib.util.spec_from_file_location('pig_demo_app',Path(__file__).with_name('app.py'))
app=importlib.util.module_from_spec(spec); spec.loader.exec_module(app)

class Tensor:
    def __init__(self,items): self.items=items
    def cpu(self): return self
    def tolist(self): return self.items

class FakeYOLO:
    def __init__(self,path): self.n=0; self.names={0:'person'} if 'yolo11n' in path else {0:'pig'}
    def predict(self,im,**opts):
        b=[10.,10.,25.,25.] if self.n==0 else [45.,10.,60.,25.]
        self.n+=1
        return [types.SimpleNamespace(boxes=types.SimpleNamespace(xyxy=Tensor([b]),conf=Tensor([.92]))) ]

def validate(poly):
    if len(set(poly))<3: raise ValueError('Invalid test polygon')
    return poly

class DemoTest(unittest.TestCase):
    def setUp(self):
        import cv2, numpy as np
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.model=self.root/'model.pt'; self.model.write_bytes(b'mock checkpoint')
        self.patches=patch.multiple(app,ROOT=self.root,WEIGHTS=self.model,EXPECTED_HASH=hashlib.sha256(self.model.read_bytes()).hexdigest()); self.patches.start()
        common=types.ModuleType('src.common'); common.check_version=lambda:None; common.device_check=lambda d:None
        business=types.ModuleType('src.business'); business.relation=lambda b,p: "INSIDE" if b[2]<32 else "OUTSIDE"; business.inside=lambda point,p: point[0]<32; business.expand=lambda b,w,h:b; business.validate_polygon=validate
        ultra=types.ModuleType('ultralytics'); ultra.YOLO=FakeYOLO
        src=types.ModuleType('src'); src.__path__=[]
        self.modules=patch.dict(sys.modules,{'src':src,'src.common':common,'src.business':business,'ultralytics':ultra}); self.modules.start()
        app.STOP.clear(); app.publish(status='idle',message='',seq=0,frame=None,preview=None,video=None,run=None,events=[],tracks=[],counts={},processed=0,total=0,timestamp=0.,speed=0.,mode=None,settings={},stable_count=None,count_state=None,event_count=0)
        self.video=self.root/'source.avi'; w=cv2.VideoWriter(str(self.video),cv2.VideoWriter_fourcc(*'MJPG'),1,(64,48)); self.assertTrue(w.isOpened())
        for i in range(9): w.write(np.full((48,64,3),i*15,dtype=np.uint8))
        w.release()
        self.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start(); self.url='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):
        app.STOP.set()
        until=time.monotonic()+4
        while app.S['status'] in app.BUSY and time.monotonic()<until: time.sleep(.02)
        self.server.shutdown(); self.server.server_close(); self.thread.join(2); self.modules.stop(); self.patches.stop(); self.tmp.cleanup()
    def req(self,path,body=None,raw=False):
        if body is not None and not raw: body=json.dumps(body).encode()
        r=urlopen(Request(self.url+path,data=body,headers={'Content-Type':'application/octet-stream' if raw else 'application/json'}),timeout=8)
        with r: return r.read()
    def js(self,*a,**kw): return json.loads(self.req(*a,**kw))
    def wait(self):
        until=time.monotonic()+10
        while time.monotonic()<until:
            s=self.js('/api/state')
            if s['status'] not in app.BUSY: return s
            time.sleep(.03)
        self.fail('Worker timed out')
    def upload(self): return self.js('/api/upload?name=test.avi',self.video.read_bytes(),raw=True)
    def settings(self): return {'polygon':[[.02,.02],[.5,.02],[.5,.8],[.02,.8]],'registered_count':1,'conf':.35,'mode':'short','device':'cpu'}
    def test_video_roundtrip(self):
        self.assertIn(b'Pig Monitor',self.req('/')); self.assertTrue(self.upload()['ok']); initial=self.js('/api/state'); self.assertEqual(initial['status'],'ready'); self.assertTrue(base64.b64decode(initial['image'].split(',')[1]).startswith(b'\xff\xd8')); self.assertNotIn('image',self.js('/api/state?after='+str(initial['seq'])))
        self.assertTrue(self.js('/api/start',self.settings())['ok']); s=self.wait(); self.assertEqual(s['status'],'done',s['message']); self.assertEqual(s['processed'],9); self.assertEqual(s['counts']['person_count'],1); self.assertEqual(s['counts']['outside_count'],1); self.assertEqual(s['event_count'],1); self.assertTrue(s['downloads']); self.assertEqual(s['settings']['session'],15)
        self.assertEqual(len(self.req('/api/download?name=frames.csv').splitlines()),10); e=json.loads(self.req('/api/download?name=events.jsonl')); self.assertEqual(e['loai'],'pig_outside_roi'); self.assertTrue(self.req('/api/event-image?name='+e['snapshot']).startswith(b'\xff\xd8')); self.assertEqual(json.loads(self.req('/api/download?name=summary.json'))['farm_validation'],'NOT_RUN')
        # Re-run: new model and distinct output directory.
        previous=s['output_dir']; self.assertTrue(self.js('/api/start',self.settings())['ok']); s=self.wait(); self.assertNotEqual(s['output_dir'],previous); self.assertEqual(s['event_count'],1)
    def test_invalid_roi_and_download(self):
        self.upload(); bad=self.settings(); bad['polygon']=[[0,0],[2,0],[0,1]]
        with self.assertRaises(HTTPError) as e:self.js('/api/start',bad)
        self.assertEqual(e.exception.code,400)
        with self.assertRaises(HTTPError):self.req('/api/event-image?name=../model.pt')
    def test_hash_mismatch(self):
        self.upload(); self.model.write_bytes(b'wrong model'); self.js('/api/start',self.settings()); s=self.wait(); self.assertEqual(s['status'],'error'); self.assertIn('SHA-256',s['message'])
    def test_corrupt_video(self):
        with self.assertRaises(HTTPError):self.js('/api/upload?name=test.avi',b'not a video',raw=True)
        self.assertEqual(self.js('/api/state')['status'],'idle')

class LogicTests(unittest.TestCase):
    def test_nested_and_area(self):
        from logic import filter_boxes
        ds=[{'bbox_raw':[0,0,50,50],'confidence':.9},{'bbox_raw':[5,5,20,20],'confidence':.7},{'bbox_raw':[45,0,95,50],'confidence':.8}]
        self.assertEqual(len(filter_boxes(ds,100,100)[0]),3)
        self.assertEqual(len(filter_boxes(ds,100,100,nested=True)[0]),2)
        self.assertEqual(len(filter_boxes(ds,100,100,min_area=3)[0]),2)
    def test_outside_hold(self):
        from logic import Monitor
        m=Monitor(5); self.assertFalse(m.step(0,5,1)['outside_active'])
        for t in range(1,5): self.assertFalse(m.step(t,4,1)['outside_active'])
        self.assertEqual(m.step(5,4,1)['events'][0]['loai'],'pig_outside_roi')
        self.assertEqual(m.step(6,5,0)['events'][0]['loai'],'outside_cleared')
    def test_gap_and_count(self):
        from logic import Monitor
        m=Monitor(5,session=8,recount=5); m.step(0,5,1)
        self.assertFalse(m.step(5,5,1)['outside_active'])
        for t in (6,7):m.step(t,5,0)
        self.assertEqual(m.step(8,5,0)['events'][-1]['loai'],'insufficient_data')
        m=Monitor(5,session=8,recount=5)
        for t in range(8):m.step(t,5,0)
        self.assertEqual(m.step(8,5,0)['events'][-1]['loai'],'dem_du')

if __name__=='__main__':unittest.main()
