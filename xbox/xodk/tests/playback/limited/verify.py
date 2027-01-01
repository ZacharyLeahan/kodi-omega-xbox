"""Offline checks on the exported evidence. No binaries, network, private logs or third-party packages needed."""
from pathlib import Path
from collections import Counter
import csv
import re

root = Path(__file__).resolve().parent

def rows(file):
    with (root / (file+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))

def digest(s):
    assert re.fullmatch('[0-9a-f]{64}', s), s

assert __debug__, 'Use ordinary Python with assertions enabled'
guests = {row['case']:row for row in rows('guests')}
tests = rows('tests')
events = rows('lifecycle')
memory = rows('memory')
clips = {row['clip'] for row in rows('media')}
for row in rows('media'):
    digest(row['sha256'])
abi={r['xbe_sha256']:r for r in rows('abi')}
assert set(abi)=={g['xbe_sha256'] for g in guests.values()}
for record in abi.values():
    for key in ('xbe_sha256','exe_sha256','text_sha256','guard_sha256'):
        digest(record[key])
    assert record['check']=='pass'
    assert record['http']=='factory=read-ahead/104 implementation=read-ahead/104'
for pair in [('proof64','trim64'),('unwind64','recover64')]:
    assert len({abi[guests[g]['xbe_sha256']]['text_sha256'] for g in pair})==1
for name, guest in guests.items():
    digest(guest['xbe_sha256'])
    assert guest['title_limit_64']=='0'
    group = [r for r in tests if r['case']==name]
    assert [int(r['trial']) for r in group]==list(range(1,1+int(guest['trials'])))
    assert all(r['clip'] in clips for r in group)
    if guest['raw_life_sha256']:
        digest(guest['raw_life_sha256'])
        check = [r for r in events if r['case']==name]
        assert guest['unbalanced_events']=='0'
        assert [int(r['step']) for r in check] == list(range(1,len(check)+1))
        assert sum(r['event']=='open+' for r in check)==len(group)
    for t in group:
        if t['assessment']=='pass':
            assert (t['last_state'],t['last_window'])==('idle','home')
            if t['clip'] not in ('silence','mpeg2'):
                assert t['worker_ok']=='1' and t['upload_ok']=='1'
                if t['check']=='stop':
                    assert t['seek_draw_ms']=='9000'
                if t['check']=='eof':
                    assert (t['eof'],t['frames_left'],t['timed_left'])==('1','0','0')

for pair in [('control64','control128'),('life64','life128'),('exact64','exact128'),
             ('proof64','proof128'),('trim64','trim128')]:
    assert len({guests[n]['xbe_sha256'] for n in pair})==1
for name in ('exact128','proof128','trim128','mode128'):
    assert all(t['assessment']=='pass' for t in tests if t['case']==name)
for name in ('exact128','exact64'):
    c=[r for r in rows('nonvideo') if r['case']==name]
    assert len(c)==5 and c[-1]['window']=='home' and not c[-1]['players']
    assert c[1]['rpc_error']==c[3]['rpc_error']=='-32602'
    assert c[2]['players']==c[3]['players']=='0' and float(c[2]['position_s'])<float(c[3]['position_s'])

for sample in memory:
    key = sample['case']
    assert sample['xbe_sha256']==guests[key]['xbe_sha256']
    assert int(sample['total_pages'])==int(guests[key]['ram_MiB'])*256
    for tag, a, b in [('ram.image.free.pages','image_pages','free_pages'),
                      ('ram.vm.committed.reserved','committed_virtual_bytes','reserved_virtual_bytes')]:
        assert any(r['case']==key and r['event']==tag and (r['a'],r['b'])==(sample[a],sample[b]) for r in events)
for before,after in [('proof64','trim64'),('proof128','trim128'),('unwind64','recover64')]:
    left,right=([r for r in memory if r['case']==n] for n in (before,after))
    assert len(left)==len(right)==2
    for a,b in zip(left,right):
        assert int(a['image_pages'])-int(b['image_pages'])==364
        assert int(b['free_pages'])-int(a['free_pages'])==364
        assert int(a['committed_virtual_bytes'])-int(b['committed_virtual_bytes'])==364*4096
        assert a['reserved_virtual_bytes']==b['reserved_virtual_bytes']
    assert [(r['clip'],r['check']) for r in tests if r['case']==before]==[(r['clip'],r['check']) for r in tests if r['case']==after]
for name in ('unwind64','recover64'):
    assert [(r['a'],r['b']) for r in events if r['case']==name and r['event']=='ram.unwind.value']==[('12','480')]*2

for table in root.glob('*sections.csv'):
    total=0
    for section in rows(table.stem):
        original=int(section['xbe_virtual'])
        trial=int(section['variant_virtual'])
        assert trial>=max(int(section['pe_virtual']),int(section['xbe_raw']))
        if trial!=original:
            assert section['section'] in ('.eh_fram','.gcc_exc') and section['flags']=='2'
            assert trial%4096==0 and original-trial==4096*int(section['removed_pages'])
            total+=int(section['removed_pages'])
    assert total==364
if (root/'artwork.csv').exists():
    for item in rows('artwork'):
        source = next(r for r in events if r['case']==item['case'] and r['step']==item['step'])
        assert (source['trial'],source['event'],source['a'],source['b']) == (
            item['trial'],'art.'+item['phase'],item['available_KiB'],item['active_texture_bytes'])
assert sum(int(row['payload_bytes']) for row in rows('tables'))==2043572
for file in root.rglob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)', file.read_text(encoding='utf8')):
        if not target.startswith('https://'):
            assert (file.parent/target).is_file(), target
print(len(guests),'boots,',len(tests),'trials,',len(events),'markers,',len(memory),'kernel snapshots')
print('Evidence checks passed.',dict(Counter(t['assessment'] for t in tests)))
