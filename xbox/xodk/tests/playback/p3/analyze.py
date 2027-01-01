"""Read-only XODK/OXOS profile analysis, local output. See README.md for measurement scope."""
from pathlib import Path
from collections import Counter,defaultdict
from bisect import bisect_left,bisect_right
import csv,json,math,statistics,hashlib,struct,subprocess,os,re,argparse,sys,shutil

HERE=Path(__file__).resolve().parent
def write_csv(path,rows):
 rows=list(rows)
 if not rows:return
 with path.open('w',encoding='utf-8',newline='') as f:
  names=list(dict.fromkeys(k for r in rows for k in r))
  w=csv.DictWriter(f,fieldnames=names,lineterminator='\n')
  w.writeheader();w.writerows(rows)

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1<<20),b''):h.update(block)
 return h.hexdigest()

def top(counter,n=4):
 return ' | '.join(f'{name} ({count})' for name,count in counter.most_common(n))
def rate(n,d):return round(100*n/d,3) if d else None
def addr(value):return f'0x{value:08x}'
def ms(value):return round(value,4)
def avg(seq):return round(statistics.mean(seq),4) if seq else None
def fmt(name,loc):return name+(f' [{loc}]' if loc else '')
def compact(s):return s.replace('(anonymous namespace)::','')
def row_keys(v):return list(dict.fromkeys(v))
def categorize(f):
 """Classify by leaf and nearest caller only. Deeper frames are preserved with no trust assumed."""
 leaf=f[0][0]; caller=f[1][0] if len(f)>1 else ''
 if leaf in ('memcpy','memmove'):
  if caller.endswith('::StoreTexels'):return 'texture_copy'
  if 'emulated_edge_mc' in caller:return 'edge_copy'
  if 'Lane::Packet' in caller:return 'stream_copy'
  return 'other_copy'
 if leaf.startswith(('xbox_prefetch_mb','prefetch_motion')):return 'prefetch'
 if 'fill_decode_caches' in leaf:return 'fill_caches'
 if 'cabac' in leaf:return 'cabac'
 if 'biweight' in leaf or leaf.startswith(('xbox_bi','xbox_weight')):return 'weight'
 if 'qpel' in leaf:return 'qpel'
 if 'chroma_mc' in leaf:return 'chroma_mc'
 if 'mc_dir_part' in leaf or 'mc_part_' in leaf or 'emulated_edge_mc' in leaf:return 'other_mc'
 if 'idct' in leaf:return 'idct'
 if 'loop_filter' in leaf or 'deblock' in leaf:return 'deblock'
 if 'mallinfo' in leaf:return 'mallinfo'
 if 'mbedtls' in leaf or 'ssl_' in leaf:return 'tls'
 if 'xodk::graphics' in leaf or leaf.startswith(('gl','CXboxPlanarVideo::Draw')):return 'graphics'
 return 'other'
def sections(path):
 with path.open('rb') as f:
  hdr=f.read(4096)
  if hdr[:4]==b'XBEH':
   base=struct.unpack_from('<I',hdr,260)[0]
   n,offset=struct.unpack_from('<II',hdr,284)
   f.seek(offset-base);raw=f.read(n*56)
   for i in range(n):
    flags,va,_,ptr,size=struct.unpack_from('<5I',raw,i*56)
    if flags&4:yield va,size,ptr
  elif hdr[:2]==b'MZ':
   pe=struct.unpack_from('<I',hdr,60)[0]
   if hdr[pe:pe+4]!=b'PE\0\0':raise ValueError('Not PE')
   n=struct.unpack_from('<H',hdr,pe+6)[0]
   opt=struct.unpack_from('<H',hdr,pe+20)[0]
   base=struct.unpack_from('<I',hdr,pe+24+28)[0]
   f.seek(pe+24+opt);raw=f.read(n*40)
   for i in range(n):
    rva,size,ptr=struct.unpack_from('<III',raw,i*40+12)
    flags=struct.unpack_from('<I',raw,i*40+36)[0]
    if flags&0x20000000:yield base+rva,size,ptr
  else:raise ValueError('Unsupported image')
def textblocks(path):
 ranges=list(sections(path))
 result={}
 with path.open('rb') as f:
  for va,n,pos in ranges:
   f.seek(pos);result[va]=f.read(n)
 return result
def at(blocks,pc,n=8):
 for va,data in blocks.items():
  if va<=pc<va+len(data):return data[pc-va:pc-va+n]
 return b''
def llvm(options,tool,args,feed=None):
 root=options.llvm or os.getenv('XODK_LLVM')
 exe=Path(root)/tool if root else shutil.which(tool)
 if isinstance(exe,Path) and not exe.with_suffix('.exe').is_file() and not exe.exists():exe=exe.parent/'bin'/tool
 if not exe:raise FileNotFoundError(tool)
 cmd=[str(exe),*map(str,args)]
 proc=subprocess.run(cmd,input=feed,text=True,encoding='utf-8',errors='replace',check=True,capture_output=True,
  creationflags=getattr(subprocess,'IDLE_PRIORITY_CLASS',0))
 return proc.stdout
def binary_proof(o,peers,output):
 pcs=Counter()
 for (fn,loc,pc),n in peers.items():
  if pc:pcs[pc]+=n
 proofs={};sym=None
 if not o.exe or not pcs:return proofs,{}
 proofs['symbol_image']=o.exe.name
 proofs['symbol_sha256']=digest(o.exe)
 pe=textblocks(o.exe)
 title={pc:n for pc,n in pcs.items() if at(pe,pc)}
 proofs['title_eip_samples']=sum(title.values())
 proofs['unique_title_eips']=len(title)
 if o.xbe:
  xb=textblocks(o.xbe)
  proofs['xbe_image']=o.xbe.name
  proofs['xbe_sha256']=digest(o.xbe)
  proofs['same_eip_bytes']=sum(at(pe,pc)==at(xb,pc) for pc in title)
  proofs['code_sections_equal']=all(at(xb,v,len(b))==b for v,b in pe.items())
 details={}
 if o.no_llvm:return proofs,details
 syms=llvm(o,'llvm-symbolizer',['--inlining','--output-style=JSON','--obj='+str(o.exe)],''.join(hex(pc)+'\n' for pc in title))
 cache={}
 for line in syms.splitlines():
  rec=json.loads(line)
  cache[int(rec['Address'],16)]=rec.get('Symbol',[])
 verified=resolved=0
 for (fn,loc,pc),count in peers.items():
  if pc not in title:continue
  s=cache.get(pc) or []
  known=bool(s and s[0].get('FunctionName'))
  actual=s[0].get('FunctionName','').lstrip('_') if s else ''
  expected=fn.lstrip('_')
  # LLVM emits the return type for C++ templates. Keep exact symbol boundaries.
  match=actual==expected or actual.startswith(expected+'(') or (' '+expected+'(') in actual
  if known:resolved+=count
  if match:verified+=count
  details[pc]={'eb':at(pe,pc).hex(),'verified_leaf':int(match) if known else None,'llvm_leaf':s[0]['FunctionName'] if known else '',
                'llvm_line':s[0].get('Line') if known else None,'inline_chain':' > '.join(v.get('FunctionName','') for v in s[:6])}
 proofs.update(llvm_name_resolved_samples=resolved,llvm_leaf_name_matches=verified)
 # Statically validate direct calls in the original PE. Inlined chains in .xprof carry names/lines but no return PCs.
 listing=llvm(o,'llvm-nm',['-n',o.exe])
 labels=[(int(m[1],16),m[2]) for m in re.finditer(r'^([0-9a-fA-F]+) [tT] (.+)$',listing,re.M)]
 hits=[];disasm=[];opcodes={}
 for (a,name),(b,_) in zip(labels,labels[1:]):
  if b<=a or b-a>100000:continue
  if not (name in ('_memcpy','_memmove','_emulated_edge_mc_8') or 'StoreTexels' in name):continue
  text=llvm(o,'llvm-objdump',['--disassemble','--start-address='+hex(a),'--stop-address='+hex(b),o.exe])
  for line in text.splitlines():
   match=re.match(r'^\s*([\da-f]+):\s+(?:[a-f\d]{2}\s+)+(.+)$',line)
   if not match:continue
   pc=int(match[1],16);inst=match[2].strip()
   opcodes[pc]=inst
   if 'call' in inst and any(x in inst for x in ['<_memcpy>','<_memmove>']):
    hits.append({'caller':name,'call_site':addr(pc),'instruction':inst})
   if pcs[pc] or (('call' in inst) and '_mem' in inst):disasm.append(dict(pc=addr(pc),function=name,instruction=inst,samples=pcs[pc]))
 for pc,v in details.items():v['instruction']=opcodes.get(pc,'')
 proofs['static_copy_calls']=hits
 write_csv(output/'copy-instructions.csv',disasm)
 return proofs,details

def bodies(d):
 c=d.get('cpuSamples') or {};strings=d['names'];frames=d.get('codeFrames') or []
 def string(i):
  return strings[i] if isinstance(i,int) and 0<=i<len(strings) else str(i)
 if c.get('frameStacks') and frames:
  return [tuple((string(frames[i][0]),string(frames[i][1])) for i in stk) or (('(no stack)',''),) for stk in c['frameStacks']]
 return [tuple((string(i),'') for i in stk) or (('(no stack)',''),) for stk in c.get('stacks',[])]
def scope_counts(c):
 pmc=c.get('counters') or {}
 return pmc.get('events') or [],pmc.get('deltas') or []
def sample_read(d,stacks):
 c=d['cpuSamples'];pcs=c.get('eips',[]);levels=c.get('levels',[]);gpu=c.get('gpu',[])
 _,deltas=scope_counts(c)
 for i,(ts,tid,idx) in enumerate(c['samples']):
  st=stacks[idx] if 0<=idx<len(stacks) else (('(invalid stack)',''),)
  yield (ts,tid,st,pcs[i] if i<len(pcs) else 0,levels[i] if i<len(levels) else None,
         gpu[i] if i<len(gpu) else None,deltas[i] if i<len(deltas) else None,categorize(st))

def caller_tables(rows,output,limit):
 leaves=Counter();chains=Counter();aggr=Counter();copies=Counter();pc=Counter();categories=Counter();threads=Counter();by_thread=Counter();pmc=defaultdict(Counter)
 for ts,tid,f,eip,lev,gpu,delta,cat in rows:
  who=f[0][0];caller=f[1] if len(f)>1 else ('(no recovered caller)','')
  leaves[who]+=1;chains[f]+=1;categories[cat]+=1;threads[tid]+=1;by_thread[tid,who]+=1
  aggr[(who,*caller)]+=1
  if who in ('memcpy','memmove'):copies[(tid,who,*caller,cat)]+=1
  pc[(*f[0],eip)]+=1
  if delta is not None:
   pmc[who]['event_0']+=delta[0];pmc[who]['event_1']+=delta[1]
 def counts(key,n):return dict(samples=n,self_pct=rate(n,len(rows)))
 write_csv(output/'self.csv',(dict(leaf=k,**counts(k,n),**pmc[k]) for k,n in leaves.most_common()))
 write_csv(output/'callers.csv',(dict(leaf=leaf,caller=fn,location=loc,**counts(leaf,n)) for (leaf,fn,loc),n in aggr.most_common()))
 write_csv(output/'memcpy.csv',(dict(thread=addr(tid),leaf=leaf,caller=fn,location=loc,category=cat,**counts(leaf,n)) for (tid,leaf,fn,loc,cat),n in copies.most_common()))
 write_csv(output/'stacks.csv',(dict(**counts(k,n),depth=len(k),chain=' <- '.join(fmt(*v) for v in k)) for k,n in chains.most_common()))
 write_csv(output/'threads.csv',(dict(thread=addr(t),leaf=k,**counts(k,n),thread_pct=rate(n,threads[t])) for (t,k),n in by_thread.most_common()))
 return pc,dict(top_functions=leaves.most_common(limit),category_samples=dict(categories.most_common()),thread_samples={addr(t):n for t,n in threads.most_common()},copy_samples=sum(copies.values()),
    copy_callers=[dict(tid=addr(t),leaf=leaf,caller=fn,location=loc,n=n) for (t,leaf,fn,loc,cat),n in copies.most_common(12)])

def analysis_frames(d,rows,output,budget,limit):
 hz=d['cpuSamples']['hz'];scale=d['cyclesPerSecond']/1000
 events=sorted(d['events'],key=lambda e:e[1]);marks=[r for r in events if r[3]==6]
 if len(marks)<2:return {}
 main=Counter(a[2] for a in marks).most_common(1)[0][0]
 markers=[a[1] for a in marks]
 n=len(marks)-1
 frame_for_record={r[5]&0xffff:i for i,r in enumerate(marks[1:])}
 last_counter=None
 names=d['names']
 decoder_candidates=Counter(t for _,t,st,_,_,_,_,cat in rows if t!=main and (cat in ('qpel','chroma_mc','prefetch','fill_caches','cabac','idct','edge_copy','weight','other_mc') or re.search(r'h264|mpeg|decode|macroblock',st[0][0],re.I)))
 if not decoder_candidates:decoder_candidates=Counter(r[1] for r in rows if r[1]!=main)
 decoder=decoder_candidates.most_common(1)[0][0] if decoder_candidates else None
 tidnames={r[0]:r[1] for r in d.get('threads',[])}
 audio={t for t,s in tidnames.items() if 'audio' in s.lower()}
 download={r[1] for r in rows if any('::Lane::Download' in v[0] or '::Lane::Ready::' in v[0] for v in r[2][:32])}
 download.discard(main);download.discard(decoder)
 download_evidence=Counter(r[1] for r in rows if r[1] in download and any('::Lane::Download' in v[0] or '::Lane::Ready::' in v[0] for v in r[2][:32]))
 thread_hits=Counter(r[1] for r in rows)
 thread_functions=defaultdict(Counter)
 for r in rows:thread_functions[r[1]][r[2][0][0]]+=1
 running_by_frame=[Counter() for _ in range(n)]
 byframe=[Counter() for _ in range(n)];samplebins=[[] for _ in range(n)]
 def which(t):return bisect_right(markers,t)-1
 def add(a,b,k):
  j=max(0,which(a))
  while j<n and markers[j]<b:
   diff=min(markers[j+1],b)-max(a,markers[j])
   if diff>0:
    if isinstance(k,int):running_by_frame[j][k]+=diff/scale
    else:byframe[j][k]+=diff/scale
   j+=1
 def role(t):return 'main' if t==main else 'worker' if t==decoder else 'audio' if t in audio else 'download' if t in download else 'other'
 sw=d.get('switches') or []
 discontinuities=0;ready={}
 for i,s in enumerate(sw):
  if i:
   a=sw[i-1]
   if a[2]!=s[1] or a[0]>=s[0]:discontinuities+=1
   else:
    add(a[0],s[0],role(a[2])+'_run_ms')
    add(a[0],s[0],a[2])
    add(a[0],s[0],'switch_window_ms')
  t,old,new,state=s[:4]
  if state==1 and old!=new:ready[old]=t
  elif old in ready:del ready[old]
  if new in ready:add(ready.pop(new),t,role(new)+'_ready_ms')
  j=which(t)
  if 0<=j<n:byframe[j]['switches']+=1
 open_wait={};open_block={};wait_runs=[]
 for e in events:
  num,t,tid,kind,key,val,aux=e[:7]
  j=which(t)
  if kind==5 and 0<=j<n and 0<=key<len(names) and names[key]=='heap used':byframe[j]['heap_walks']+=1
  elif kind==7:open_wait[(tid,key)]=t
  elif kind==8 and (tid,key) in open_wait:
   start=open_wait.pop((tid,key))
   add(start,t,'gpu_wait_ms')
   wait_runs.append((t-start)/scale)
  elif kind==26:open_block[tid]=t
  elif kind==27 and tid in open_block:add(open_block.pop(tid),t,role(tid)+'_blocked_ms')
  elif kind==23 and 0<=j<n:byframe[j]['vblanks']+=1
  elif kind==24:
   pair=val if isinstance(val,list) else (val&0xffffffff,(val>>32)&0xffffffff)
   # FRAME_COUNTERS is emitted after its own marker, sometimes after a heap walk.
   # The counter interval runs from the prior counter timestamp, not from the marker.
   dst=frame_for_record.get(aux)
   if dst is not None and last_counter is not None and (aux-last_counter[0])&0xffff==1:
    byframe[dst]['pmc_record0']+=pair[0];byframe[dst]['pmc_record1']+=pair[1];byframe[dst]['pmc_frames']+=1
    byframe[dst]['pmc_record_ms']=ms((t-last_counter[1])/scale)
   last_counter=(aux,t)
 if rows:
  first=rows[0][0];last=rows[-1][0]
  add(first,last,'sample_span_ms')
  samples_ts=[r[0] for r in rows]
  for r in rows:
   j=which(r[0])
   if 0<=j<n:samplebins[j].append(r)
 else:first=last=0;samples_ts=[]
 frames=[];cats=sorted({s[7] for s in rows})
 for i,(a,b) in enumerate(zip(markers,markers[1:])):
  iv=byframe[i];rr=samplebins[i];duration=(b-a)/scale
  byleaf=Counter(s[2][0][0] for s in rr)
  bins=Counter(s[7] for s in rr)
  gpustats=[s[5] for s in rr if s[5] is not None]
  sched=iv['switch_window_ms']>duration-.01
  covered=first<=a and last>=b
  edges=[a]+[s[0] for s in rr]+[b]
  max_gap=max(y-x for x,y in zip(edges,edges[1:]))/scale
  coverage=rate(len(rr),duration*hz/1000) if covered else None
  well_sampled=bool(hz) and covered and bool(rr) and coverage>=65 and max_gap<=max(10,5000/hz)
  rec=dict(frame=marks[i+1][5],open_ms=ms((a-markers[0])/scale),end_ms=ms((b-markers[0])/scale),duration_ms=ms(duration),vblanks=iv['vblanks'],gpu_wait_ms=ms(iv['gpu_wait_ms']),switch_complete=int(sched),sample_complete=int(covered),sample_dense=int(well_sampled),samples=len(rr),sample_nominal_pct=coverage,max_sample_gap_ms=ms(max_gap) if covered else None)
  for k in ('main_run_ms','worker_run_ms','audio_run_ms','download_run_ms','other_run_ms','main_ready_ms','worker_ready_ms','switches'):rec[k]=ms(iv[k]) if sched else None
  rec.update(heap_walks=iv['heap_walks'],download_samples=sum(s[1] in download for s in rr))
  for k in ('main_blocked_ms','worker_blocked_ms'):rec[k]=ms(iv[k])
  rec.update(main_samples=sum(s[1]==main for s in rr),worker_samples=sum(s[1]==decoder for s in rr),gpu_observations=len(gpustats),gpu_busy_pct=rate(sum(bool(s[2]) for s in gpustats),len(gpustats)),gpu_backlog_pct=rate(sum(s[0]!=s[1] for s in gpustats),len(gpustats)),top=top(byleaf))
  if any(s[6] is not None for s in rr):
   for p in range(2):rec['pmc_sample_'+str(p)]=sum(s[6][p] for s in rr if s[6] is not None)
  if iv['pmc_frames']:
   for k in ['pmc_record0','pmc_record1','pmc_frames','pmc_record_ms']:rec[k]=iv[k]
  rec.update({k+'_samples':bins[k] for k in cats})
  frames.append(rec)
 window=Counter()
 for k,v in enumerate(running_by_frame):
  if frames[k]['switch_complete']:window.update(v)
 write_csv(output/'thread-window.csv',(dict(tid=addr(t),role=role(t),name=tidnames.get(t,''),scheduled_ms=ms(total),cpu_window_pct=rate(total,sum(window.values())),all_samples=thread_hits[t],download_stack_hits=download_evidence[t],sample_pct=rate(thread_hits[t],len(rows)),top_leaf=top(thread_functions[t],5)) for t,total in window.most_common()))
 write_csv(output/'thread-intervals.csv',(dict(frame=frames[k]['frame'],duration_ms=frames[k]['duration_ms'],thread=addr(t),role=role(t),scheduled_ms=ms(dur),samples=sum(s[1]==t for s in samplebins[k]),swap_wait_ms=frames[k]['gpu_wait_ms']) for k,v in enumerate(running_by_frame) if frames[k]['switch_complete'] for t,dur in v.most_common()))
 write_csv(output/'frames.csv',frames)
 outliers=sorted(frames,key=lambda r:-r['duration_ms'])
 write_csv(output/'outliers.csv',outliers[:limit])
 write_csv(output/'sampled-outliers.csv',[f for f in outliers if f['sample_dense']][:limit])
 cohorts=[]
 for family,test in [('all',lambda r:True),('scheduled',lambda r:r['switch_complete']),('dense',lambda r:r['sample_dense'] and r['switch_complete'])]:
  observed=[f for f in frames if test(f)]
  for kind,pred in [('every',lambda x:True),('budget',lambda x:x<=budget),('late',lambda x:x>budget),('double',lambda x:x>budget*2)]:
   ff=[f for f in observed if pred(f['duration_ms'])]
   if not ff:continue
   tot=sum(v['samples'] for v in ff)
   desc=dict(window=family,group=kind,frames=len(ff),samples=tot)
   for k in ('duration_ms','gpu_wait_ms','main_run_ms','worker_run_ms','main_ready_ms','worker_ready_ms','audio_run_ms','download_run_ms','other_run_ms','worker_blocked_ms','main_blocked_ms','max_sample_gap_ms','switches'):
    desc['mean_'+k]=avg([f[k] for f in ff if f[k] is not None])
   for name in cats:
    key=name+'_samples'; desc[name+'_pct']=rate(sum(f[key] for f in ff),tot)
    desc[name+'_hits_per_frame']=round(sum(f[key] for f in ff)/len(ff),3)
   cohorts.append(desc)
 for key,predicate in [('heavy_download',lambda f:f['download_run_ms']>=10),('heap_walk',lambda f:f.get('mallinfo_samples',0)>0),('neither',lambda f:f['download_run_ms']<1 and not f['heap_walks'] and f.get('mallinfo_samples',0)==0)]:
  ff=[f for f in frames if f['switch_complete'] and predicate(f)]
  if not ff:continue
  cohorts.append(dict(window='special',group=key,frames=len(ff),samples=sum(f['samples'] for f in ff),**{'mean_'+k:avg([f[k] for f in ff]) for k in ('duration_ms','gpu_wait_ms','main_run_ms','worker_run_ms','main_ready_ms','worker_ready_ms','audio_run_ms','download_run_ms','other_run_ms','worker_blocked_ms','main_blocked_ms','switches')}))
 write_csv(output/'cohorts.csv',cohorts)
 return dict(marker_intervals=n,interval_mean_ms=avg([i['duration_ms'] for i in frames]),budget_ms=budget,sample_window_start_ms=ms((first-markers[0])/scale) if rows else None,sample_window_end_ms=ms((last-markers[0])/scale) if rows else None,
   num_sample_full=sum(i['sample_complete'] for i in frames),num_dense=sum(i['sample_dense'] for i in frames),num_switch_full=sum(i['switch_complete'] for i in frames),switch_discontinuities=discontinuities,main_tid=addr(main),worker_tid=addr(decoder) if decoder else None,
   longest_sample_gap_ms=ms(max((b-a for a,b in zip(samples_ts,samples_ts[1:])),default=0)/scale),mean_gpu_wait_interval_ms=avg(wait_runs),gpu_busy_pct=rate(sum(bool(s[5][2]) for s in rows if s[5]),sum(bool(s[5]) for s in rows)))

def heap_brackets(d,rows,output):
 # count('free memory') is immediately before the optional periodic mallinfo() call.
 # The following count('heap used') occurs after it. Intersect scheduler residency with this window.
 ev=sorted(d['events'],key=lambda e:e[1])
 freq=d['cyclesPerSecond']/1000
 sw=d.get('switches') or [];stamps=[s[0] for s in sw]
 names=d['names'];pending={};out=[];marker=None
 times=[r[0] for r in rows]
 for seq,time,tid,kind,key,value,extra in ev:
  if kind==6:
   marker=value;pending.clear()
   continue
  if kind!=5 or key<0 or key>=len(names):continue
  if names[key]=='free memory':pending[tid]=(time,seq)
  elif names[key]=='heap used' and tid in pending and marker is not None:
   begin,start_seq=pending.pop(tid)
   spans=Counter()
   for i in range(max(0,bisect_right(stamps,begin)-1),min(len(sw)-1,bisect_left(stamps,time))):
    a,b=sw[i],sw[i+1]
    if a[2]==b[1] and b[0]>a[0]:
     spans[a[2]]+=max(0,min(b[0],time)-max(a[0],begin))
   valid=sum(spans.values())==time-begin
   hits=rows[bisect_left(times,begin):bisect_left(times,time)]
   self_sites=[s for s in hits if s[1]==tid and 'mallinfo' in s[2][0][0]]
   parents=sum(any('EndFrameNow' in z[0] for z in s[2][:8]) for s in self_sites)
   out.append(dict(open_marker=marker,end_marker=marker+1,begin_sequence=start_seq,end_sequence=seq,
     wall_ms=ms((time-begin)/freq),main_ms=ms(spans[tid]/freq) if valid else None,
     other_ms=ms((time-begin-spans[tid])/freq) if valid else None,
     samples=len(hits),mallinfo_hits=len(self_sites),endframenow_hits=parents,
     heap_used_bytes=value,thread=addr(tid)))
 write_csv(output/'heap-walks.csv',out)
 covered=[r['main_ms'] for r in out if r['main_ms'] is not None]
 return dict(brackets=len(out),scheduled=len(covered),mean_ms=avg(covered),min_ms=min(covered,default=None),max_ms=max(covered,default=None),mallinfo_hits=sum(r['mallinfo_hits'] for r in out),endframenow_hits=sum(r['endframenow_hits'] for r in out))

def process(o):
 capture=o.profile
 dst=o.output or HERE/capture.stem
 dst.mkdir(parents=True,exist_ok=True)
 d=json.loads(capture.read_text(encoding='utf-8-sig'))
 if d.get('format')!='xodk-profile':raise ValueError('Expected xodk-profile data')
 if not d.get('cpuSamples'):
  d['cpuSamples']={'samples':[],'stacks':[],'hz':0}
  if not d.get('pmc'):raise ValueError('No CPU or performance counter data')
 c=d['cpuSamples']
 rows=sorted(sample_read(d,bodies(d)),key=lambda r:r[0])
 n=len(rows)

 peers,summary=caller_tables(rows,dst,o.top)
 proof,info=binary_proof(o,peers,dst)
 summary['periodic_heap']=heap_brackets(d,rows,dst)
 write_csv(dst/'eips.csv',(dict(leaf=fn,line=loc,eip=addr(pc),samples=count,self_pct=rate(count,n),**info.get(pc,{})) for (fn,loc,pc),count in peers.most_common()))
 f=analysis_frames(d,rows,dst,1000/o.fps,o.top)
 evs,deltas=scope_counts(c)
 summary['pmc_aggregate']=d.get('pmc')
 if not evs:evs=(d.get('pmc') or {}).get('events') or []
 summary.update(deeper_indicator_samples=sum(any('(deeper than the sample)' in fn for fn,_ in r[2]) for r in rows))
 if evs:
  write_csv(dst/'pmc.csv',(dict(index=j,event=name,total_in_sample_intervals=sum(v[j] for v in deltas if v),n_intervals=len(deltas),aggregate_total=((d.get('pmc') or {}).get('totals') or [None,None])[j]) for j,name in enumerate(evs)))
 summary.update(capture=capture.name,capture_sha256=digest(capture),cpu_samples=n,hz=c['hz'],stack_cut=c.get('stackCut',0),stack_scan=c.get('scan'),dropped=c.get('dropped'),sampler=c.get('mode'),kernel=d.get('kernel'),pmc_supported=d.get('debuggerFeatures',{}).get('pmc'),pmc_events=evs,pmc_totals=[sum(v[i] for v in deltas if v) for i in range(2)] if deltas else [],timeline=f,binary=proof)
 (dst/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
 print(capture.stem, 'samples',n, 'memcpy/move',summary['copy_samples'],'upload',summary['category_samples'].get('texture_copy',0),'dense intervals',f.get('num_dense'),'binary checked',proof.get('code_sections_equal'),'leaf agreement',proof.get('llvm_leaf_name_matches'),'/',proof.get('llvm_name_resolved_samples'),flush=True)
 if proof.get('code_sections_equal') is False:print('WARNING: executable code sections differ. Check artifact identity.',file=sys.stderr)
 if proof.get('llvm_name_resolved_samples') and proof['llvm_leaf_name_matches']<.9*proof['llvm_name_resolved_samples']:print('WARNING: leaf symbols may be mismatched. Review eips.csv.',file=sys.stderr)
 return summary

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('profile',type=Path)
 p.add_argument('--output',type=Path)
 p.add_argument('--exe',type=Path,help='Matching symbolized debug PE')
 p.add_argument('--xbe',type=Path,help='Matching Xbox executable to check against PE text')
 p.add_argument('--llvm',type=Path,help='LLVM bin directory or LLVM root')
 p.add_argument('--no-llvm',action='store_true')
 p.add_argument('--top',type=int,default=20)
 p.add_argument('--fps',type=float,default=24000/1001,help='Nominal source FPS for diagnostic cohorts')
 args=p.parse_args()
 if args.fps<=0 or args.top<1:p.error('Specify a positive frame rate and top count')
 process(args)
