"""Optional readback in a local headless Chromium executable with a fresh profile."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile
from . import world as w,lens
from .surface import require,dump


def probe(browser):
    path=Path(browser).expanduser().resolve(strict=True)
    require(path.is_file(),'expected a local Chromium executable')
    raw=(w.HERE/'lens.html').read_text()
    require(raw==lens.render() and raw.count('</body>')==1,'different lens')
    js=(w.HERE/'lens_checks.js').read_text()
    require('</script>' not in js,'unexpected script boundary')
    copy=raw.replace('</body>','<script>\n'+js+'\n</script></body>')
    results=[]
    for width in (360,1320):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            page=folder/'test.html'
            page.write_text(copy)
            args=[str(path),'--headless','--disable-background-networking','--disable-gpu',
                  '--disable-sync','--no-first-run','--no-default-browser-check',
                  '--user-data-dir='+str(folder/'profile'),'--window-size='+str(width)+',920',
                  '--dump-dom',page.as_uri()]
            p=subprocess.run(args,check=True,capture_output=True,text=True,timeout=120)
            hit=re.search('<output>([^<]+)</output>',p.stdout)
            require(hit is not None,'browser assertion failed')
            out=json.loads(hit[1])
            require(out['n']==792 and out['edges']==432 and out['width']==width and
                    out['sets']==out['second']==out['neither']==8,'unexpected browser coverage')
            results.append(out)
    require({k:v for k,v in results[0].items() if k!='width'}==
            {k:v for k,v in results[1].items() if k!='width'},'views disagree')
    return results


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Pass one trusted local Chromium executable.')
    print(dump(probe(sys.argv[1])))
