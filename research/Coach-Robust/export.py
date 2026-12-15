"""Quantize the paired-reach average, maintaining a normalized legal policy for each state."""
import base64,json,hashlib,sys
from pathlib import Path
from audit import raw,np,HERE
def encode(table):
    buf=bytearray()
    for wild in (0,1):
        for a in (0,*range(13,61)):
            if wild and a%6==1 or not wild and not a:continue
            for row in table[wild,a]:
                assert np.isclose(row.sum(),1)
                units=row*65535
                counts=units.astype(int)
                delta=65535-counts.sum()
                if delta:
                    counts[np.argsort(-(units-counts),kind='stable')[:delta]]+=1
                actions=np.flatnonzero(counts)
                buf.append(len(actions))
                for j,b in enumerate(actions):
                    assert b==0 and a or 13<=b<=60 and b>a
                    buf.append(int(b))
                    if j+1<len(actions):
                        buf.extend(int(counts[b]).to_bytes(2,'little'))
    return bytes(buf)
def export(path,folder=HERE):
    source=raw(path)
    encoded=encode(source)
    payload=dict(schema='dice.robust.1',id='robust',sha256=hashlib.sha256(encoded).hexdigest(),
                 data=base64.b64encode(encoded).decode('ascii'))
    contents=json.dumps(payload,separators=(',',':'))
    script=(HERE/'runtime.js.in').read_text().replace('@@POLICY@@',contents)
    (folder/'robust.json').write_text(contents+'\n')
    (folder/'robust.js').write_text(script)
    print('export',len(encoded),payload['sha256'],len(script))
if __name__=='__main__':export(Path(sys.argv[1]))
