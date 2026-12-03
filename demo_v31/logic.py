"""Pure geometry / temporal monitoring. No individual identities."""
import math
from collections import deque

def area(b): return max(0,b[2]-b[0])*max(0,b[3]-b[1])
def intersection(a,b): return area((max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])))
def filter_boxes(ds,w,h,min_area=0,max_area=100,nested=False):
    kept=[]; removed=[]
    for d in sorted(ds,key=lambda d:d['confidence'],reverse=True):
        b=d['bbox_raw']; a=area(b); pct=100*a/(w*h)
        reason=None
        if not a or not min_area<=pct<=max_area: reason='area'
        elif nested:
            for k in kept:
                c=k['bbox_raw']; ca=area(c)
                # Only remove much smaller, lower-scoring, almost contained boxes.
                if a<=.65*ca and intersection(b,c)/a>=.90 and d['confidence']<=k['confidence']-.10:
                    reason='nested'; break
        if reason: removed.append({**d,'reason':reason})
        else: kept.append(d)
    return kept,removed

class Monitor:
    def __init__(self,registered,hold=5,cooldown=300,session=15,recount=10):
        self.registered=registered; self.hold=hold; self.cooldown=cooldown; self.session=session; self.recount=recount
        self.start=None; self.last=None; self.since=None; self.last_alert=None; self.active=False; self.samples={}; self.retry=False
    def step(self,t,inside,outside):
        if not math.isfinite(t) or (self.last is not None and t<=self.last): raise ValueError('Timestamp must increase')
        events=[]; gap=self.last is not None and t-self.last>1.; self.last=t
        if gap or not outside:
            if self.active: events.append(dict(loai='outside_cleared' if not gap else 'outside_interrupted',timestamp_s=t,outside_count=outside))
            self.since=None; self.active=False; self.last_alert=None
        if outside:
            if self.since is None:self.since=t
            if t-self.since>=self.hold:
                self.active=True
                if self.last_alert is None or t-self.last_alert>=self.cooldown:
                    events.append(dict(loai='pig_outside_roi',timestamp_s=t,outside_count=outside,reminder=self.last_alert is not None)); self.last_alert=t
        if self.start is None: self.start=t
        duration=self.recount if self.retry else self.session
        bucket=int(t-self.start)
        if 0<=bucket<duration: self.samples[bucket]=min(self.samples.get(bucket,inside),inside)
        windows=[min(self.samples[k+j] for j in range(5)) for k in self.samples if all(k+j in self.samples for j in range(5))]
        stable=max(windows) if windows else None
        if t-self.start>=duration:
            if len(self.samples)/duration<.8 or stable is None: kind='insufficient_data'; self.retry=False
            elif stable==self.registered: kind='dem_du'; self.retry=False
            elif stable>self.registered: kind='overcount_review'; self.retry=False
            elif not self.retry: kind='recount'; self.retry=True
            else: kind='dem_thieu'; self.retry=False
            events.append(dict(loai=kind,timestamp_s=t,stable_count=stable,registered_count=self.registered)); self.start=t; self.samples={}
        return {'events':events,'outside_elapsed':max(0,t-self.since) if self.since is not None else 0,'outside_active':self.active,'stable_preview':stable}
