"""Turn the three finished notebooks into pages of the website.

A notebook normally needs special software. These pages show the same text, code and results in any
browser, on any phone.   Run after the notebooks:   python -m scripts.build_notebook_pages
(needs `pip install nbconvert pillow`; the website itself does not)
"""

import base64
import io
import re
from html import escape, unescape
from pathlib import Path

import nbformat
from nbconvert import HTMLExporter
from nbconvert.preprocessors import CoalesceStreamsPreprocessor
from PIL import Image

from scripts.build_site_data import BRANCH, REPOSITORY, with_preview

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGES = [
    ("lab-1", "M1L1-Extract-Structured-JSON-from-Restaurant-Text-Using-LLMs.ipynb", "Lab 1: text to tidy records",
     "210 restaurant descriptions go in, 210 finished cards come out. Every step is here, with a plain-words note above each piece of code."),
    ("lab-2", "M1L2-Process-Multimodal-Data-with-LLMs.ipynb", "Lab 2: photos to words",
     "An AI that can see describes 109 recipe photos and 9 photos by a diner, so that pictures can be searched like text."),
    ("lab-3", "M1L3-Restaurant-Data-Management-UI.ipynb", "Lab 3: the front desk",
     "A menu for looking after the restaurant file: look up, add, edit and delete, always with a final question before anything changes."),
]
WHAT_THE_PICTURES_SHOW = {  # in the order in which they appear, for people who cannot see them
    "lab-2": ("The photo that belongs to the first recipe, a Margherita pizza",
              "Three recipe photos, each with the AI's description printed underneath",
              "The first photo from the diner's visits, a bright dining room full of plants"),
}


def move_pictures_out(html: str, name: str) -> str:
    """Pictures inside a notebook are very large. Save them as small files next to the page."""
    folder = SITE / "notebooks" / "img"
    folder.mkdir(parents=True, exist_ok=True)
    count = 0

    def move(match):
        nonlocal count
        count += 1
        picture = Image.open(io.BytesIO(base64.b64decode(match[1]))).convert("RGB")
        picture.thumbnail((1400, 1400))
        file = folder / f"{name}-{count}.webp"
        picture.save(file, "WEBP", quality=80, method=6)
        shape = ' class="square"' if picture.height > 0.8 * picture.width else ""
        known = WHAT_THE_PICTURES_SHOW.get(name, ())
        shows = known[count - 1] if count <= len(known) else "The picture made by the step above"
        return f'<img src="notebooks/img/{file.name}" alt="{escape(shows)}" width="{picture.width}" height="{picture.height}"{shape} loading="lazy">'

    return re.sub(r'<img[^>]*?src="data:image/(?:png|jpeg);base64,([^"]+)"[^>]*>', move, html)


def long_results_by_keyboard(html: str) -> str:
    """Long results scroll inside their box, so people without a mouse must be able to reach the box."""
    first, *results = html.split('<div class="output_area">')
    for i, result in enumerate(results):
        text = re.sub(r"<[^>]+>", "", result.split("</pre>")[0])
        lines_on_a_phone = sum(1 + len(line) // 30 for line in unescape(text).splitlines())
        reachable = ' tabindex="0" role="group" aria-label="Result"' if lines_on_a_phone > 15 else ""
        results[i] = f'<div class="output_area"{reachable}>{result}'
    return first + "".join(results)


def page(name: str, file: str, title: str, lead: str) -> str:
    notebook = nbformat.read(ROOT / "notebooks" / file, 4)
    notebook, _ = CoalesceStreamsPreprocessor().preprocess(notebook, {})  # one box per result
    exporter = HTMLExporter(template_name="basic", exclude_input_prompt=True, exclude_output_prompt=True)
    body, _ = exporter.from_notebook_node(notebook)
    body = long_results_by_keyboard(move_pictures_out(body, name))
    body = re.sub(r'<a class="anchor-link"[^>]*>.*?</a>', "", body)
    body = re.sub(r"<(/?)h1\b", r"<\1h2", body)  # the page has its own main title
    address = f"notebooks/{name}.html"
    body = re.sub(r'href="#', f'href="{address}#', body)
    heads = re.findall(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', body, flags=re.S)
    plain = lambda s: re.sub(r"<[^>]+>|\*", "", s).strip()
    contents = "".join(f'<li><a href="{address}#{key}">{plain(text)}</a></li>' for key, text in heads[1:])

    shell = (SITE / "guide.html").read_text("utf-8")
    head, rest = shell.split('<a class="skip"', 1)
    header = rest[: rest.index('<main id="main">')].replace('href="#main"', f'href="{address}#main"')
    head = re.sub(r"<title>.*?</title>", f"<title>{escape(title)} | Connoisseur Companion</title>", head)
    head = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{escape(lead)}">', head)
    head = re.sub(r'\s*<script type="module"[^>]*></script>', "", head)
    head = head.replace("<title>", '<base href="../">\n<title>', 1).replace("</head>", '<link rel="stylesheet" href="css/notebook.css">\n</head>')
    head = with_preview(head, address)
    foot = shell[shell.index("<!-- foot:start -->"):]
    return f'''{head}<a class="skip"{header}<main id="main">
<section class="band page-head sea">
  <h1>{escape(title)}</h1>
  <p class="lead">{escape(lead)}</p>
  <p class="buttons"><a class="button quiet" href="{REPOSITORY}/blob/{BRANCH}/notebooks/{file}">See it on GitHub</a></p>
</section>
<div class="notebook-frame">
  <nav class="contents" aria-label="In this notebook"><h2>In this notebook</h2><ol>{contents}</ol></nav>
  <article class="notebook">{body}</article>
</div>
</main>
{foot}'''


def main() -> None:
    (SITE / "notebooks").mkdir(exist_ok=True)
    for name, file, title, lead in PAGES:
        if not (ROOT / "notebooks" / file).exists():
            print("  not there yet:", file)
            continue
        target = SITE / "notebooks" / f"{name}.html"
        target.write_text(page(name, file, title, lead), encoding="utf-8")
        print(f"  {target.name}: {target.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
