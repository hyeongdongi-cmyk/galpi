"""Build the Chrome review HTML from the three existing GALPI previews."""
import argparse
import base64
import json
import mimetypes
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("mood-draft", "style-board")
GROUPS = {
    "mood-draft": {"logo", "app", "books", "bottles", "emotion", "goods", "sea", "video", "fonts"},
    "style-board": set(),
}

SHELL = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,"><title>갈피 | Chrome 검토용 시안</title>
<style>
*{box-sizing:border-box}
body{margin:0;height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr);background:#f8f6f0;color:#272522;font:400 16px/1.4 var(--preview-text,system-ui)}
nav{display:flex;justify-content:center;gap:.25rem .6rem;flex-wrap:wrap;padding:.25rem .55rem;border-bottom:1px solid #c9bdae}
button{min-height:44px;font:inherit;color:inherit;border:0;border-bottom:2px solid transparent;background:transparent;padding:.45rem .65rem;cursor:pointer}
button[aria-current=page]{font-weight:600;border-color:#683f36}
button:focus-visible{outline:2px solid #683f36;outline-offset:1px}
main, iframe{height:100%;width:100%;border:0;display:block}
iframe[hidden]{display:none}
</style></head>
<body>
<nav aria-label="검토 시안">
 <button type="button" data-page="mood-draft" aria-current="page">전체 시안</button>
 <button type="button" data-page="style-board">스타일 보드</button>
</nav>
<main id="pages"></main>
<script type="application/json" id="package">__PAYLOAD__</script>
<script>
const bundle=JSON.parse(document.querySelector('#package').textContent);
const fontStyle=document.createElement('style');
fontStyle.textContent=bundle.fontCss;
document.head.append(fontStyle);
const frames=new Map();
const buttons=[...document.querySelectorAll('[data-page]')];
const childBoot = `
window.galpiMedia = key => {
 const value=mediaFiles[key];
 if(!value || !value.startsWith('data:video/')) return value;
 const comma=value.indexOf(',');
 const bytes=Uint8Array.from(atob(value.slice(comma+1)), char=>char.charCodeAt(0));
 return URL.createObjectURL(new Blob([bytes],{type:'video/mp4'}));
};
document.addEventListener('click',event=>{
 const link=event.target.closest('a[href]');
 if(!link)return;
 const href=link.getAttribute('href');
 if(href.startsWith('#')){
  const target=document.getElementById(href.slice(1));
  if(target){event.preventDefault();target.scrollIntoView();}
  return;
 }
});
addEventListener('message',event=>{
 if(event.source===parent && event.data?.galpiPause)document.querySelector('video')?.pause();
});
`;
function show(name){
 if(!Object.hasOwn(bundle.pages,name))return;
 if(!frames.has(name)){
  const frame=document.createElement('iframe');
  frame.title=buttons.find(button=>button.dataset.page===name).textContent;
  const media=Object.fromEntries(Object.entries(bundle.assets).filter(([path])=>bundle.groups[name].includes(path.split('/')[2])));
  const boot='<scr'+'ipt>const mediaFiles='+JSON.stringify(media)+';'+childBoot+'</scr'+'ipt>';
  frame.srcdoc=bundle.pages[name]
   .replace('<link rel="stylesheet" href="pretendard-gov.css">',()=>'<style>'+bundle.fontCss+'</style>')
   .replace('</head>',()=>boot+'</head>');
  frames.set(name,frame);
  document.querySelector('#pages').append(frame);
 }
 for(const [page,frame] of frames){
  frame.hidden=page!==name;
  if(frame.hidden)frame.contentWindow.postMessage({galpiPause:true},'*');
 }
 for(const button of buttons){
  if(button.dataset.page===name)button.setAttribute('aria-current','page');
  else button.removeAttribute('aria-current');
 }
}
for(const button of buttons)button.addEventListener('click',()=>show(button.dataset.page));
show('mood-draft');
</script></body></html>
"""


def optimize_video(source, destination):
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "fast",
            "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", str(destination),
        ],
        check=True,
    )


def data_url(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def read_page(name, packages):
    page = (ROOT / "preview" / f"{name}.html").read_text(encoding="utf-8")
    shared_style = '<link rel="stylesheet" href="design-system.css">'
    if shared_style in page:
        css = (ROOT / "preview" / "design-system.css").read_text(encoding="utf-8")
        page = page.replace(shared_style, f"<style>\n{css}</style>", 1)
    for url, value in packages.items():
        if value.startswith("data:font/"):
            page = page.replace(f'url("{url}")', f'url("{value}")')
    return page


def build(output, encoded_video):
    packages = {}
    for category in sorted(set.union(*GROUPS.values())):
        for path in sorted((ROOT / "assets" / category).iterdir()):
            if not path.is_file():
                continue
            key = "../" + path.relative_to(ROOT).as_posix()
            mime = mimetypes.guess_type(path.name)[0]
            if mime in ("image/png", "video/mp4", "font/otf"):
                packages[key] = data_url(encoded_video if mime == "video/mp4" else path, mime)
    font_css = (ROOT / "preview" / "pretendard-gov.css").read_text(encoding="utf-8")
    font_css = re.sub(
        r'url\("(\.\./assets/fonts/[^"]+\.woff)"\)',
        lambda match: f'url("{data_url(ROOT / match[1][3:], "font/woff")}")',
        font_css,
    )
    bundle = {
        "fontCss": font_css,
        "pages": {name: read_page(name, packages) for name in PAGES},
        "groups": {name: sorted(groups) for name, groups in GROUPS.items()},
        "assets": {key: value for key, value in packages.items() if not value.startswith("data:font/")},
    }
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    output.write_text(SHELL.replace("__PAYLOAD__", payload), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "preview" / "GALPI-Chrome.html")
    parser.add_argument("--encoded-video", type=Path, help="Reuse a previously optimized copy.")
    args = parser.parse_args()
    if args.encoded_video:
        build(args.output, args.encoded_video)
    else:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "ad.mp4"
            optimize_video(ROOT / "assets" / "video" / "갈피광고.mp4", video)
            build(args.output, video)
