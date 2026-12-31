"""Exercise every embedded strategy and slider with a temporary profile in local Chrome."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from scripts.ticket_view import OUT,dataset

script="""<script>
let total=0;
for (let tag of ['original','later','holdout']) {
 group(tag);
 for (let i=0;i<list.length;i++){
   $('ticket').value=String(i);$('ticket').onchange({target:$('ticket')});
   if(idx!==i)throw Error("case");
   if(document.body.scrollWidth>window.innerWidth)throw Error("horizontal overflow");
   for(let m of Object.keys(list[i].runs)){
     const sel=$('right').querySelector('select');
     sel.value=m;sel.onchange();$('limit').value=$('limit').max;render();
     if(document.body.innerText.includes("undefined"))throw Error("unknown");
     if(document.querySelectorAll("#right .event").length!==list[i].runs[m].length)throw Error("step mismatch");
     $('limit').value='1';render();if(document.querySelectorAll("#right .event").length!==1)throw Error('slider');
     $('limit').value=$('limit').max;render();total++;
   }
 }
}
document.body.dataset.checked=total;
</script>"""


def smoke(browser):
    payload=dataset()
    n=sum(len(c["runs"]) for c in payload)
    html=(OUT/"replay.html").read_text().replace("</html>",script+"</html>")
    with TemporaryDirectory() as tmp:
        page=Path(tmp)/"smoke.html"
        page.write_text(html)
        for width in (1280,520):
            dom=subprocess.run([browser,"--headless","--disable-background-networking","--disable-sync",
                "--no-first-run","--user-data-dir="+tmp+"/profile","--dump-dom",
                "--window-size="+str(width)+",950",page.as_uri()],capture_output=True,timeout=90,check=True)
            if f'data-checked="{n}"'.encode() not in dom.stdout:
                raise ValueError("Incomplete user interface check at "+str(width))
            print(width,"px",len(payload),"cases",n,"histories OK")


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("browser",help="Chrome or Chromium executable")
    smoke(parser.parse_args().browser)
