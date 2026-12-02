"""Optional lightweight independent business demonstration; never used in training."""
import math
from dataclasses import dataclass


def expand(box,width,height,ratio=.12):
    x1,y1,x2,y2=map(float,box)
    if not all(math.isfinite(x) for x in (x1,y1,x2,y2)) or not(0<=x1<x2<=width and 0<=y1<y2<=height): raise ValueError('Invalid raw bbox')
    dx=(x2-x1)*ratio/2; dy=(y2-y1)*ratio/2
    return [max(0.,x1-dx),max(0.,y1-dy),min(width,x2+dx),min(height,y2+dy)]


def cross(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def on(a,b,p): return abs(cross(a,b,p))<=1e-9 and min(a[0],b[0])-1e-9<=p[0]<=max(a[0],b[0])+1e-9 and min(a[1],b[1])-1e-9<=p[1]<=max(a[1],b[1])+1e-9

def intersects(a,b,c,d):
    if any((on(a,b,c),on(a,b,d),on(c,d,a),on(c,d,b))): return True
    return cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0

def edges(p): return list(zip(p,p[1:]+p[:1]))

def validate_polygon(p):
    p=[tuple(map(float,x)) for x in p]
    if len(p)<3 or len(set(p))!=len(p) or not all(math.isfinite(x) for a in p for x in a): raise ValueError('ROI invalid')
    if abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in edges(p)))<1e-9: raise ValueError('ROI zero area')
    e=edges(p)
    for i,(a,b) in enumerate(e):
        for j,(c,d) in enumerate(e):
            if j<=i or j==i+1 or (i==0 and j==len(e)-1): continue
            if intersects(a,b,c,d): raise ValueError('ROI self-intersection')
    return p

def inside(p,poly):
    result=False
    for a,b in edges(poly):
        if on(a,b,p): return True
        if (a[1]>p[1])!=(b[1]>p[1]) and p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0]: result=not result
    return result

def relation(box,poly):
    x1,y1,x2,y2=box; rect=[(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
    hit=any(intersects(a,b,c,d) for a,b in edges(rect) for c,d in edges(poly))
    corners=[inside(p,poly) for p in rect]
    if all(corners) and not hit: return 'INSIDE'
    if hit or any(corners) or any(x1<=x<=x2 and y1<=y<=y2 for x,y in poly): return 'BOUNDARY'
    return 'OUTSIDE'

@dataclass
class Track:
    owned:bool=False
    since:float|None=None
    last:float=0.
    escaped:bool=False
    state:str='UNKNOWN'
    return_since:float|None=None
    last_alert:float|None=None

class Engine:
    """One camera/pen instance. Input raw observed boxes and tracker IDs; no prediction through gaps."""
    def __init__(self,polygon,registered,hold=5.,cooldown=300.,max_gap=1.,return_hold=1.,session=900.,recount=120.,coverage=.8):
        self.poly=validate_polygon(polygon); self.registered=int(registered); self.hold=hold; self.cooldown=cooldown; self.max_gap=max_gap; self.return_hold=return_hold; self.session=session; self.recount=recount; self.coverage=coverage; self.tracks={}; self.last=None; self.start=None; self.samples={}; self.recounting=False
        if self.registered<0 or min(hold,cooldown,max_gap,return_hold,session,recount)<=0 or not 0<coverage<=1: raise ValueError('Invalid config')
    def process(self,t,detections,valid=True):
        t=float(t)
        if not math.isfinite(t) or (self.last is not None and t<=self.last): raise ValueError('timestamp must increase')
        gap=self.last is not None and t-self.last>self.max_gap; self.last=t; events=[]; seen=set(); counts={'inside_count':0,'outside_count':0,'boundary_count':0}
        if gap or not valid:
            for s in self.tracks.values(): s.since=None; s.return_since=None
        for d in detections if valid else []:
            b=d['bbox_raw']; tid=d.get('track_id'); rel=relation(b,self.poly); cx=(b[0]+b[2])/2; cy=(b[1]+b[3])/2
            if inside((cx,cy),self.poly): counts['inside_count']+=1
            if rel=='OUTSIDE': counts['outside_count']+=1
            elif rel=='BOUNDARY': counts['boundary_count']+=1
            if tid is None: continue
            if tid in seen: raise ValueError('duplicate track ID in frame')
            seen.add(tid); s=self.tracks.setdefault(tid,Track(last=t)); continuous=t-s.last<=self.max_gap and not gap
            if not continuous: s.since=None; s.return_since=None
            s.last=t
            if rel=='INSIDE':
                s.owned=True; s.since=None
                if s.escaped:
                    if s.return_since is None: s.return_since=t
                    if t-s.return_since>=self.return_hold: s.escaped=False; s.state='RETURNED'; s.last_alert=None
                    else: s.state='RETURN_PENDING'
                else: s.state='INSIDE'; s.return_since=None
            elif rel=='BOUNDARY': s.since=None; s.return_since=None; s.state='BOUNDARY'
            elif not s.owned: s.state='UNKNOWN'
            else:
                s.return_since=None
                if s.escaped: s.state='ESCAPED'
                else:
                    if s.since is None: s.since=t
                    if t-s.since>=self.hold: s.escaped=True; s.state='ESCAPED'; s.last_alert=None
                    else: s.state='OUTSIDE_PENDING'
                if s.escaped and (s.last_alert is None or t-s.last_alert>=self.cooldown):
                    events.append({'loai':'lac_chuong','track_id':tid,'timestamp_s':t,'reminder':s.last_alert is not None}); s.last_alert=t
        for tid,s in list(self.tracks.items()):
            if tid not in seen: s.since=None; s.return_since=None; s.state='LOST_ESCAPE' if s.escaped else 'LOST'
            if not s.escaped and t-s.last>max(60.,self.max_gap): del self.tracks[tid]
        counts.update(detected_count=len(detections) if valid else 0,confirmed_escape_count=sum(s.state=='ESCAPED' for s in self.tracks.values()),lost_escape_count=sum(s.state=='LOST_ESCAPE' for s in self.tracks.values()),unresolved_escape_count=sum(s.escaped for s in self.tracks.values()),pending_escape_count=sum(s.state=='OUTSIDE_PENDING' for s in self.tracks.values()))
        if self.start is None: self.start=t
        duration=self.recount if self.recounting else self.session
        bucket=int(t-self.start)
        if valid and 0<=bucket<duration: self.samples[bucket]=min(self.samples.get(bucket,counts['inside_count']),counts['inside_count'])
        if t-self.start>=duration:
            # Each bucket represents one second. Missing bucket invalidates its 5-bin window.
            windows=[min(self.samples[k+j] for j in range(5)) for k in self.samples if all(k+j in self.samples for j in range(5))]
            stable=max(windows) if windows else None
            if len(self.samples)/duration<self.coverage or stable is None: state='insufficient_data'; self.recounting=False
            elif stable==self.registered: state='dem_du'; self.recounting=False
            elif stable>self.registered: state='overcount_review'; self.recounting=False
            elif not self.recounting: state='recount'; self.recounting=True
            else: state='dem_thieu'; self.recounting=False
            events.append({'loai':state,'timestamp_s':t,'stable_count':stable,'registered_count':self.registered}); self.start=t; self.samples={}
        return {**counts,'states':{str(k):v.state for k,v in self.tracks.items()},'events':events,'valid':valid}
