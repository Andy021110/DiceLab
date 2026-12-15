"""Offline checks for pooled 64-game reports. Optional second argument is an
exported e-wolf report with V1, V2 and the same consecutive batches for each.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = Path(sys.argv[1] if len(sys.argv)>1 else ROOT/'DiceLab.html').resolve().as_uri()


def fixture():
    """Adversarial synthetic inputs, not player scores."""
    versions = [dict(v=i, digest=str(i)*64, note='<img onerror=alert(1)>',
                     source='</pre><script>throw 42</script>',mode='static') for i in (1,2,3)]
    jobs=[]
    def add(name,v,batch,counts,status='done'):
        j=dict(version=v, batch=batch, games=64, scenario=name, status=status,
               experiment='E%04d' % (len(jobs)+1))
        if status=='done':
            j.update(wins=sum(counts), verified=True, hash='f'*64,
                     blocks=[[4,w,0,0] for w in counts])
        jobs.append(j)
    # Only 2..17 are common. The unmatched batches have extreme scores.
    for i in range(1,19):
        if i<=17:
            add('e-wolf',1,i,[0 if i==1 else 2]*16)
        if i>=2:
            add('e-wolf',2,i,[4]*16 if i==18 else [3]*5+[1]*5+[3]*6)
    add('e-wolf',1,18,[],status='pending')
    add('e-wolf',2,1,[],status='failed')
    for i in range(1,17):
        add('a-wolf',1,i,[4]*16)
        add('c-steady',1,i,[0]*16)
        add('c-steady',2,i+16,[4]*16)
        for scenario in ('d-pace','b-bluff','f-listen'):
            for v in (1,2,3):
                add(scenario,v,i,[v]*16)
    for i in range(1,16):
        add('e-veil',1,i,[4]*16)
    total=64*len(jobs)
    return dict(schema='dicelab.research.1',project='test',limit=1000000,used=total-64,
                reserved=64,available=1000000-total,versions=versions,experiments=jobs,final=None)


def check(p):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.set_default_timeout(6000)
    p.goto(URL+'#research')
    q=p.locator
    def upload(d):
        q('[data-file]').set_input_files(dict(name='test.json',mimeType='application/json',
                                              buffer=json.dumps(d).encode()))
    def shape(w):
        p.set_viewport_size(dict(width=w,height=900))
        p.wait_for_timeout(70)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    def counts(block):
        return q('[data-sr-'+block+'] .rx-sr-score small').all_text_contents()
    def rival(scene):
        q('[data-sr-rival]').select_option(scene)
    def text():
        return q('[data-sr-summary]').inner_text()

    q('.rx-log').wait_for()
    assert not q('.rx-series').count()
    d=fixture()
    upload(d)
    q('.rx-series').wait_for()
    assert q('[data-sr-rival] option').count()==6
    assert '共同完成 16 场' in text() and '2 场未配对' in text()
    assert counts('focus')==['160 胜','80 胜'] and counts('all')==['512 胜','608 胜']
    assert '低 25.00 个百分点' in text() and '高 9.38 个百分点' in text()
    assert not q('.rx-scroll table').count()
    assert not q('.rx-version img,.rx-version script').count()
    q('[data-sr-test]').select_option('1')
    assert counts('focus')==['80 胜','160 胜']
    q('[data-sr-open]').click()
    assert q('[data-pool]').input_value()=='e-wolf/2/64'
    assert q('[data-single-version]').input_value()=='1'
    q('[data-single-version]').select_option('2')
    assert 'V2' in q('.rx-version').inner_text()
    q('[data-sr-from]').fill('7')
    q('[data-sr-to]').fill('10')
    assert '共同完成 4 场' in text() and counts('focus')==['20 胜','40 胜']
    q('[data-sr-to]').fill('6')
    assert '起始批次' in text() and not q('[data-sr-open]').is_visible()
    rival('a-wolf')
    assert counts('focus')==['512 胜'] and '第 33–64 局' in text()
    rival('c-steady')
    assert '没有共同' in text()
    q('[data-sr-base]').select_option('0')
    assert counts('focus')==['128 胜'] and '第 1–8 局' in text()
    rival('d-pace')
    assert '第 33–40 局' in text() and counts('focus')==['64 胜','96 胜']
    q('[data-sr-base]').select_option('1')
    assert counts('focus')==['32 胜','96 胜']
    for w in (320,390,825,865,950,1380):
        shape(w)
    for scenario in ('b-bluff','f-listen'):
        rival(scenario)
        assert counts('focus')==['512 胜','768 胜'] and not counts('all')
    for patch in ({'blocks':[[8,0,0,0]]*8}, {'batch':0}, {'scenario':'__proto__'},
                  {'hash':['e'*64]}, {'experiment':['E9999']}, {'batch':2}):
        invalid=deepcopy(d)
        invalid['experiments'][0].update(patch)
        upload(invalid)
        q('.rx-alert').wait_for(state='visible')
        assert '计数不一致' in q('.rx-alert').inner_text()
        assert counts('focus')==['512 胜','768 胜']
    print('PASS six windows, non-overlapping, partial, reversed, single-version and invalid imports.')
    if len(sys.argv)>2:
        payload=json.loads(Path(sys.argv[2]).read_bytes())
        upload(payload)
        q('[data-sr-rival] option').first.wait_for(state='attached')
        p.wait_for_function("document.querySelector('[data-sr-rival]').options.length===1")
        jobs=payload['experiments']
        for field,start,end in (('focus',5,10),('all',0,16)):
            totals=[sum(sum(b[1] for b in j['blocks'][start:end])
                        for j in jobs if j['version']==v) for v in (1,2)]
            assert counts(field)==[f'{n:,} 胜' for n in totals]
            print(field,totals)
        if payload.get('project')=='series-demo' and len(jobs)==512:
            assert '2.85 至 3.83' in q('[data-sr-focus] .rx-ci').inner_text()
            assert '3.62 至 4.28' in q('[data-sr-all] .rx-ci').inner_text()
            q('[data-sr-to]').fill('64')
            assert '2.70 至 4.65' in q('[data-sr-focus] .rx-ci').inner_text()
            q('[data-sr-to]').fill('16')
            assert '3.48 至 7.77' in q('[data-sr-focus] .rx-ci').inner_text()
            q('[data-sr-to]').fill('256')
        for w in (390,1320):
            shape(w)
        print('PASS independent imported e-wolf totals')
    assert not errors,errors


if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        check(b.new_page(offline=True,reduced_motion='reduce'))
        b.close()
