"""Rebuild the single-file offline game from the checked-in web assets."""
from pathlib import Path
import base64

def bundle():
    root=Path(__file__).resolve().parents[1]
    web=root/'web'
    import re
    from mimetypes import guess_type
    source=(web/'index.html').read_text()
    def style(match):
        css=(web/match[1]).read_text()
        def image(m):
            path=web/m[1]
            raw=base64.b64encode(path.read_bytes()).decode('ascii')
            return 'url(data:'+guess_type(str(path))[0]+';base64,'+raw+')'
        css=re.sub(r'url\((room/[-A-Za-z_0-9.]+)\)',image,css)
        return '<style>\n'+css+'\n</style>'
    def script(match):
        return '<script>\n'+(web/match[1]).read_text()+'\n</script>'
    s=re.sub(r'<link rel="stylesheet" href="([-a-z]+\.css)">',style,source)
    s=re.sub(r'<script src="([-a-z]+\.js)"></script>',script,s)
    assert '<script src=' not in s and 'rel="stylesheet"' not in s and 'url(room/' not in s
    (root/'DiceLab.html').write_text(s)

if __name__=='__main__':
    bundle()
