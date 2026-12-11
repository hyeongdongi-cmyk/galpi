"""Build separate offline HTML files for the landing page and style board."""
import argparse
import base64
import json
import mimetypes
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
ASSET_GROUPS = {"logo", "app", "bottles", "emotion", "goods", "place", "sea", "video", "fonts"}
COVER_MIME_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}

MEDIA_BOOT = """<script type="application/json" id="galpi-assets">__PAYLOAD__</script>
<script>
{
 const mediaFiles=JSON.parse(document.querySelector('#galpi-assets').textContent);
 window.galpiMedia=key=>{
  const value=mediaFiles[key];
  if(!value || !value.startsWith('data:video/')) return value;
  const bytes=Uint8Array.from(atob(value.slice(value.indexOf(',')+1)), char=>char.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes],{type:'video/mp4'}));
 };
}
</script>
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


def build(output, style_board_output, encoded_video):
    catalog_path = ROOT / "preview" / "book-catalog.js"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8").strip().removeprefix("const BOOK_CATALOG = ").removesuffix(";"))
    packages = {}
    for category in sorted(ASSET_GROUPS):
        directory = ROOT / "assets" / category
        if category == "place" and not directory.is_dir():
            continue
        paths = directory.rglob("*") if category in {"goods", "place"} else directory.iterdir()
        for path in sorted(paths):
            if not path.is_file():
                continue
            key = "../" + path.relative_to(ROOT).as_posix()
            mime = "font/otf" if path.suffix.lower() == ".otf" else mimetypes.guess_type(path.name)[0]
            if category in {"app", "goods", "place"} and path.suffix.lower() in COVER_MIME_TYPES:
                packages[key] = data_url(path, COVER_MIME_TYPES[path.suffix.lower()])
            elif mime in ("image/png", "video/mp4", "font/otf"):
                packages[key] = data_url(encoded_video if mime == "video/mp4" else path, mime)
    for books in catalog.values():
        for book in books:
            cover = book.get("cover")
            if cover:
                image = Path(cover)
                mime = COVER_MIME_TYPES.get(image.suffix.lower())
                if image.parent != Path("../assets/books") or mime is None:
                    raise ValueError(f"Invalid book cover asset: {cover}")
                packages[cover] = data_url(ROOT / "assets" / "books" / image.name, mime)
    font_css = (ROOT / "preview" / "pretendard-gov.css").read_text(encoding="utf-8")
    font_css = re.sub(
        r'url\("(\.\./assets/fonts/[^"]+\.woff)"\)',
        lambda match: f'url("{data_url(ROOT / match[1][3:], "font/woff")}")',
        font_css,
    )
    font_link = '<link rel="stylesheet" href="pretendard-gov.css">'
    media_files = {url: data for url, data in packages.items() if not data.startswith("data:font/")}
    payload = json.dumps(media_files, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    landing = read_page("mood-draft", packages).replace(font_link, f"<style>\n{font_css}</style>", 1)
    favicon = "../assets/logo/galpi-symbol.png"
    landing = landing.replace(f'href="{favicon}"', f'href="{packages[favicon]}"', 1)
    catalog_json = json.dumps(catalog, ensure_ascii=False).replace("<", "\\u003c")
    landing = landing.replace('<script src="book-catalog.js"></script>', f"<script>const BOOK_CATALOG = {catalog_json};</script>", 1)
    landing = landing.replace("</head>", MEDIA_BOOT.replace("__PAYLOAD__", payload) + "</head>", 1)
    output.write_text(landing, encoding="utf-8")

    style_board = read_page("style-board", packages).replace(font_link, f"<style>\n{font_css}</style>", 1)
    style_board_output.write_text(style_board, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "preview" / "GALPI-Chrome.html")
    parser.add_argument("--style-board-output", type=Path)
    parser.add_argument("--encoded-video", type=Path, help="Reuse a previously optimized copy.")
    args = parser.parse_args()
    style_board_output = args.style_board_output or args.output.with_name("GALPI-Style-Board.html")
    if args.output.resolve() == style_board_output.resolve():
        parser.error("The landing page and style board need separate output paths.")
    if args.encoded_video:
        build(args.output, style_board_output, args.encoded_video)
    else:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "ad.mp4"
            optimize_video(ROOT / "assets" / "video" / "갈피광고.mp4", video)
            build(args.output, style_board_output, video)
