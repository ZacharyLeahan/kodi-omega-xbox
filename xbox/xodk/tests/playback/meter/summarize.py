# SPDX-License-Identifier: GPL-2.0-or-later
"""Read the lab screen trace. No codec or device dependency."""
from pathlib import Path
from collections import Counter
from statistics import median,mean
import struct,json,sys,math
headers='MAGIC WATCH W H FPS1000 HZ OPENMS RUNMS PLAYMS ENDMS CLOSEMS IDLE0 IDLE1 KIB0 KIBMIN KIB1 DECODED RENDERED QUEUE_DRY OVERRUN LATE SAMPLES FINISHED DRAWS LOST SEEK SEEKMS SEEKPTS SEEKDRAW SWAPFAIL AUDIO0 AUDIO1 DROP0 DROP1 LIMIT PRE HIGH MAXREAD READMS READCOUNT MAXDECODE VIDEOMS AUDIOMS SOURCE APUFRAME0 ABI APUFRAME1 APUHZ PENDING MAXQUEUED CHUNK FRAME0 FRAME1 OPEN0 OPEN1 DIRECT DETOUR REQUEST SHORTREAD MISSING READERR MIXRATE MICROS POST'.split()
def parse(path):
 data=Path(path).read_bytes()
 a=dict(zip(headers,struct.unpack('<64I',data[:256])))
 if a['MAGIC']!=0x464d4f31 or a['ABI'] not in (32,36) or len(data)!=256+a['ABI']*a['DRAWS']:raise ValueError('not a complete screen trace')
 rows=list(struct.iter_unpack('<8I' if a['ABI']==32 else '<9I',data[256:]))
 return a,rows
def pct(nums,p):
 return sorted(nums)[max(0,math.ceil(len(nums)*p/100)-1)] if nums else None
def summary(path):
 a,r=parse(path)
 diff=lambda i,j:(a[i]-a[j])&0xffffffff
 fps=a['FPS1000']/1000
 shown=[row for row in r if row[5] and row[6]]
 n=len(shown)
 if n<2 or not a['ENDMS'] or not fps:raise ValueError('insufficient measured frames '+str([n,a]))
 gaps=[(b[6]-a[6])&0xffffffff for a,b in zip(shown,shown[1:])]
 intervals=[(b[0]-a[0])*fps/1e6 for a,b in zip(shown,shown[1:])]
 # Nominal 60 Hz. Independent measured rate can be estimated over long clips.
 span=sum(gaps)/60.0
 elapsed=diff('ENDMS','PLAYMS')/1000
 holds=[1000*g/60 for g in gaps]
 # Positive video lead. Use the middle of the open vblank interval
 # to estimate scanout, with +/- 8.34ms phase ambiguity at 60Hz. The
 # player media clock is a scheduling estimate, not measured HDMI sound.
 def delay(x):return max(0.,(((x[6]-x[4])&0xffffffff)-0.5))*1000/60
 sync=[(x[0]-x[3])/1000-delay(x) for x in shown]
 draw=[x[7]/1000 for x in shown]
 times=[(b[1]-a[1])&0xffffffff for a,b in zip(shown,shown[1:])]
 levels=Counter(gaps)
 actual=len(set(x[0] for x in shown))
 result=dict(name=Path(path).stem,width=a['W'],height=a['H'],fps=fps,hz=a['HZ'],decoded=a['DECODED'],submitted=a['RENDERED'],draws=a['DRAWS'],shown=n,unique=actual,first=shown[0][0],last=shown[-1][0],delivery_errors=n-actual+a['SWAPFAIL']+a['LOST']+a['PENDING']+len(r)-n,missing=sum(max(0,round(d)-1) for d in intervals),reverse=sum(d<=0 for d in intervals),cadence_errors=sum(abs(d-1)>.04 for d in intervals),p95_hold=round(pct(holds,95),2),p99_hold=round(pct(holds,99),2),max_hold=round(max(holds),2),holds_ge100=sum(h>=100 for h in holds),holds=sorted(levels.items()),wall=elapsed,vsync_span=round(span,3),measured_hz=round(diff('FRAME1','FRAME0')/elapsed,3),speed=round((shown[-1][0]-shown[0][0])/1e6/span,5),rate=round((n-1)/span,3),first_draw=(shown[0][1]-a['OPENMS'])&0xffffffff,first_scan_est=round(((shown[0][1]-a['OPENMS'])&0xffffffff)+delay(shown[0]),1),queue_empty=a['QUEUE_DRY'],apu=diff('AUDIO1','AUDIO0') if a['WATCH'] else None,apu_drop=diff('DROP1','DROP0') if a['WATCH'] else None,late=a['LATE'],overflow=a['OVERRUN'],cpu=round(100*(1-diff('IDLE1','IDLE0')/1000/elapsed),2),min_mib=round(a['KIBMIN']/1024,2),free_open=round(a['KIB0']/1024,2),free_close=round(a['KIB1']/1024,2),audio_seconds=round(a['SAMPLES']/a['HZ'],4) if a['HZ'] else None,clock_offset=round(median(sync),2),abs_p95=round(pct([abs(t) for t in sync],95),2),abs_max=round(max(map(abs,sync)),2),eof=a['FINISHED'],direct=a['DIRECT'],max_read_ms=a['MAXREAD'],max_decode=round(a['MAXDECODE']/1000,2),max_draw=round(max(draw),2),mean_draw=round(mean(draw),2),vtotal=a['VIDEOMS'],atotal=a['AUDIOMS'],readtotal=a['READMS'],stop=diff('CLOSEMS','ENDMS'),seek=a['SEEK'],seek_delay=diff('SEEKDRAW','SEEKMS') if a['SEEKMS'] and a['SEEKDRAW'] else None)
 if a['WATCH']:
  ring=[max(0,(x[8]&65535)-(x[8]>>16)) for x in shown if len(x)>=9 and (x[8]>>16)<=50]
  if ring:
   av=[offset+max(0,(x[8]&65535)-(x[8]>>16)) for offset,x in zip(sync,shown) if (x[8]>>16)<=50]
   result.update(lead_ms=median(ring),lead_p95=pct(ring,95),lead_samples=len(ring),
                 av_est=round(median(av),2),av_est_p95=round(pct(list(map(abs,av)),95),2))
  result.update(device_opens=diff('OPEN1','OPEN0'),apu_rate=a['APUHZ'],apu_chunk=a['CHUNK'],apu_frames=diff('APUFRAME1','APUFRAME0'))
 if a['MIXRATE']:
  result.update(mixer_rate=a['MIXRATE'],mix_checked=a['REQUEST'],mix_missed=a['MISSING'],mix_short=a['SHORTREAD'],mix_errors=a['READERR'],mix_excl=diff('ENDMS','POST') if a['POST'] else None)
 return result
if __name__=='__main__':
 for p in sys.argv[1:]:print(json.dumps(summary(p)))
