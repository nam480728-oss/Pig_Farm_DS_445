import tempfile, unittest, csv, math
from pathlib import Path
from unittest.mock import patch
from src.data import parse_label, audit, working_copy, subset
from src.evaluation import iou, match, per_image, summarize
from src.business import expand, relation, Engine, validate_polygon
from src.training import LRMonitor, read_config, validate_config

class Labels(unittest.TestCase):
    def test_valid(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.txt'; p.write_text('0 .5 .5 .2 .3\n'); self.assertEqual(len(parse_label(p)),1)
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.txt'
            for x in ('1 .5 .5 .2 .3','0 nan .5 .2 .3','0 .1 .5 .8 .2','0 .5 .5 0 .3','0 .5 .5 .2','0 .5 .5 .2 .3\n0 .5 .5 .2 .3'):
                with self.subTest(x=x):
                    p.write_text(x); self.assertRaises(ValueError,parse_label,p)
    def test_audit_copy(self):
        import cv2, numpy as np
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'ĐACN'/'data'; project=Path(t)/'ĐACN'/'Pig_Det_V3'; project.mkdir(parents=True)
            for i,s in enumerate(('train','val','test')):
                (root/'images'/s).mkdir(parents=True); (root/'labels'/s).mkdir(parents=True)
                im=np.full((30,40,3),30+i*70,np.uint8); p=root/'images'/s/(s+'.jpg'); cv2.imwrite(str(p),im); (root/'labels'/s/(s+'.txt')).write_text('0 .5 .5 .2 .2\n')
            r=audit(root,official=False); self.assertEqual(r['errors'],[])
            with patch('src.data.ROOT',project):
                a=working_copy(r,'none'); b=working_copy(r,'disk'); self.assertNotEqual(a.parent,b.parent)
                self.assertFalse((a.parent/'images/test').exists()); self.assertEqual(a,working_copy(r,'none'))
                self.assertTrue((working_copy(r,'none',test=True).parent/'images/test').exists())
                (a.parent/'images/train/train.npy').write_bytes(b'cache'); self.assertRaises(RuntimeError,working_copy,r,'none')
                fresh=working_copy(r,'none',fresh=True); self.assertNotEqual(a.parent,fresh.parent)
                self.assertFalse(list(root.rglob('*.npy')))
                (b.parent/'labels/train/train.txt').write_text('bad'); self.assertRaises(RuntimeError,working_copy,r,'disk')
            (root/'images/test/test.jpg').write_bytes((root/'images/train/train.jpg').read_bytes()); self.assertTrue(any('exact duplicate' in x for x in audit(root,official=False)['errors']))
    def test_subset(self):
        rows=[{'split':s,'image':str(i)} for s in ('train','val','test') for i in range(10)]
        a=subset(rows,.3,42,.2); self.assertEqual(len(a),5); self.assertEqual(a,subset(rows,.3,42,.2)); self.assertNotIn('test',{x['split'] for x in a})

class Metrics(unittest.TestCase):
    def test_iou(self):
        self.assertEqual(iou((0,0,1,1),(0,0,1,1)),1); self.assertEqual(iou((0,0,1,1),(1,0,2,1)),0); self.assertAlmostEqual(iou((0,0,2,2),(1,0,3,2)),1/3)
    def test_one_to_one(self):
        b=(0,0,.2,.2); pred=[(b,.9),(b,.8)]; self.assertEqual(match(pred,[b]),[0]); r=summarize([per_image(pred,[b],'x')]); self.assertEqual((r['tp'],r['fp'],r['fn']), (1,1,0)); self.assertEqual(r['mae'],1); self.assertEqual(r['precision'],.5)
    def test_correct_count_wrong_detection(self):
        r=summarize([per_image([((.8,.8,1,1),.9)],[(0,0,.2,.2)],'x')]); self.assertEqual(r['exact_count'],1); self.assertEqual(r['recall'],0)
    def test_crowded(self):
        b=(0,0,.1,.1); c=(.01,0,.11,.1); r=summarize([per_image([(b,.9)],[b,c],'x')]); self.assertEqual(r['crowded_support'],2); self.assertEqual(r['crowded_recall'],.5)

class Geometry(unittest.TestCase):
    def test_expand(self):
        b=expand((10,20,30,60),100,100); self.assertAlmostEqual(b[2]-b[0],22.4); self.assertAlmostEqual(b[3]-b[1],44.8); self.assertEqual(expand((0,0,10,10),10,10),[0,0,10,10]); self.assertRaises(ValueError,expand,(1,1,0,0),10,10)
    def test_relation(self):
        p=[(0,0),(10,0),(10,10),(0,10)]; self.assertEqual(relation((1,1,2,2),p),'INSIDE'); self.assertEqual(relation((10,2,11,3),p),'BOUNDARY'); self.assertEqual(relation((11,2,12,3),p),'OUTSIDE'); self.assertEqual(relation((-1,-1,11,11),p),'BOUNDARY')
    def test_concave(self):
        p=validate_polygon([(0,0),(10,0),(10,3),(3,3),(3,10),(0,10)]); self.assertEqual(relation((4,4,6,6),p),'OUTSIDE'); self.assertEqual(relation((2,2,4,4),p),'BOUNDARY')
    def test_invalid_polygon(self): self.assertRaises(ValueError,validate_polygon,[(0,0),(10,10),(0,10),(10,0)])

class Escape(unittest.TestCase):
    def setUp(self): self.e=Engine([(0,0),(10,0),(10,10),(0,10)],2); self.ins=(1,1,2,2); self.out=(11,1,12,2)
    def ds(self,b,*ids): return [{'bbox_raw':b,'track_id':x} for x in ids]
    def test_multiple_and_return(self):
        self.e.process(0,self.ds(self.ins,1,2))
        for t in range(1,6): self.assertEqual(self.e.process(t,self.ds(self.out,1,2))['confirmed_escape_count'],0)
        r=self.e.process(6,self.ds(self.out,1,2)); self.assertEqual(r['confirmed_escape_count'],2); self.assertEqual(len(r['events']),2)
        r=self.e.process(7,self.ds(self.out,1)); self.assertEqual(r['lost_escape_count'],1); self.assertEqual(r['unresolved_escape_count'],2); self.assertEqual(r['events'],[])
        self.e.process(8,self.ds(self.ins,1)); r=self.e.process(9,self.ds(self.ins,1)); self.assertEqual(r['unresolved_escape_count'],1)
    def test_missing_resets(self):
        self.e.process(0,self.ds(self.ins,1)); self.e.process(1,self.ds(self.out,1)); self.e.process(2,[])
        for t in range(3,8): self.assertEqual(self.e.process(t,self.ds(self.out,1))['confirmed_escape_count'],0)
        self.assertEqual(self.e.process(8,self.ds(self.out,1))['confirmed_escape_count'],1)
    def test_unknown(self):
        for t in range(10): self.assertEqual(self.e.process(t,self.ds(self.out,3))['confirmed_escape_count'],0)
    def test_partial_cross(self):
        self.e.process(0,self.ds(self.ins,1))
        for t in range(1,10): self.assertEqual(self.e.process(t,self.ds((9,1,11,2),1))['confirmed_escape_count'],0)
    def test_time_gap(self):
        self.e.process(0,self.ds(self.ins,1)); self.e.process(1,self.ds(self.out,1)); self.assertEqual(self.e.process(8,self.ds(self.out,1))['confirmed_escape_count'],0)
    def test_cooldown_new_track(self):
        self.e.process(0,self.ds(self.ins,1,2));
        for t in range(1,7): r=self.e.process(t,self.ds(self.out,1)+self.ds(self.ins,2))
        self.assertEqual(len(r['events']),1)
        for t in range(7,13): r=self.e.process(t,self.ds(self.out,1,2))
        self.assertEqual(r['confirmed_escape_count'],2); self.assertEqual([x['track_id'] for x in r['events']],[2])
    def test_count_session(self):
        e=Engine([(0,0),(10,0),(10,10),(0,10)],2,session=6,recount=6)
        for t in range(7): r=e.process(t,self.ds(self.ins,1,2))
        self.assertEqual(r['events'][0]['loai'],'dem_du')
    def test_recount(self):
        e=Engine([(0,0),(10,0),(10,10),(0,10)],2,session=6,recount=6)
        for t in range(7): r=e.process(t,self.ds(self.ins,1))
        self.assertEqual(r['events'][0]['loai'],'recount')
        for t in range(7,13): r=e.process(t,self.ds(self.ins,1))
        self.assertEqual(r['events'][0]['loai'],'dem_thieu')
    def test_insufficient(self):
        e=Engine([(0,0),(10,0),(10,10),(0,10)],2,session=6)
        e.process(0,self.ds(self.ins,1)); r=e.process(6,[],valid=False); self.assertEqual(r['events'][0]['loai'],'insufficient_data')

class LR(unittest.TestCase):
    def test_config(self):
        c=read_config(); validate_config(c); self.assertRaises(ValueError,validate_config,{**c,'warmup_epochs':3})
    def test_actual_torch_steps(self):
        import torch
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'lr.csv'; a=torch.nn.Parameter(torch.tensor([1.])); b=torch.nn.Parameter(torch.tensor([2.])); opt=torch.optim.AdamW([{'params':[a]},{'params':[b]}],lr=.0005)
            m=LRMonitor(p,.0005); m.attach(opt)
            for i in range(3): opt.zero_grad(); (a.square()+b.square()).sum().backward(); opt.step()
            self.assertEqual(m.step,3)
            with p.open() as f: self.assertEqual(len(list(csv.DictReader(f))),6)
            opt.param_groups[1]['lr']=.001; self.assertRaises(RuntimeError,opt.step); m.close()
    def test_attach_new_optimizer(self):
        import torch
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'lr.csv'; a=torch.nn.Parameter(torch.tensor([1.])); opt=torch.optim.AdamW([a],lr=.0005); m=LRMonitor(p,.0005); m.attach(opt); opt.step(); new=torch.optim.AdamW([a],lr=.0005); m.attach(new); new.step(); self.assertEqual(m.step,2); m.close()

if __name__=='__main__': unittest.main()
