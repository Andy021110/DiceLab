"""Repack only reviewed, byte-identical files from the release manifest.

No Git commands, credentials, deployment or network traffic. Run from any folder.
Rebuild sources and inspect any new files before updating the manifest.
"""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import argparse
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LEDGER = 'SHA256SUMS'
SAMPLE = 'research/DiceLab-Research/projects/switch-study/'
STUDIES = 'research/DiceLab-Research/projects/'


def verify(path):
    parts=PurePosixPath(path).parts
    if (not parts or '..' in parts or path.startswith('/') or '\\' in path or
            str(PurePosixPath(path)) != path or
            any(p.startswith('.') and p not in {'.gitignore','.gitattributes'} for p in parts) or
            (path.startswith(STUDIES) and not path.startswith(SAMPLE)) or
            path.startswith(('research/League/runs/', 'research/DiceLab-Challenge/runs/')) or
            path.endswith(('-shm','-wal','-journal','.pem','.key','.pyc'))):
        raise ValueError('Unexpected path: '+path)
    p=ROOT/path
    if p.resolve()!=p or not p.is_file():
        raise ValueError('Missing file or symlink: '+path)
    return p


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    entries={}
    for line in (ROOT/LEDGER).read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1)
        verify(name)
        if name in entries or name==LEDGER:
            raise ValueError('Duplicate entry: '+name)
        entries[name]=digest
    needed={'index.html','DiceLab.html','README.md','PROMPTS.md','.gitignore','.gitattributes',
            'MCP.html','research/DiceLab-Research/api/tools.json','research/DiceLab-Research/api/examples.json',
            'web/track-data.js','web/round-scores.js'}
    if not needed.issubset(entries):
        raise ValueError('Release manifest lacks required files')
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        full=Path(tmp)/'DiceLab-完整实验包.zip'
        site=Path(tmp)/'DiceLab-静态网页.zip'
        with zipfile.ZipFile(full,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            for name,digest in entries.items():
                z.write(verify(name),'DiceLab/'+name)
            z.write(verify(LEDGER),'DiceLab/'+LEDGER)
        with zipfile.ZipFile(full) as z, zipfile.ZipFile(site,'w',compression=zipfile.ZIP_DEFLATED) as web:
            for name,digest in entries.items():
                data=z.read('DiceLab/'+name)
                if sha256(data).hexdigest()!=digest:
                    raise ValueError('File changed: '+name)
                if name in ('index.html','DiceLab.html','MCP.html'):
                    web.writestr(name,data)
            web.writestr('.nojekyll','')
        with zipfile.ZipFile(site) as z:
            if z.testzip() or set(z.namelist())!={'index.html','DiceLab.html','MCP.html','.nojekyll'}:
                raise ValueError('Static package failed')
        for p in (full,site):
            print(p.name,p.stat().st_size,'bytes')
            p.replace(out/p.name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'dist')
    build(parser.parse_args().out.resolve())
