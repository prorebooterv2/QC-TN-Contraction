"""build_deck.py — assemble the decks from deck/shell.html and their act files.

    python export/build_deck.py [main|short|all]      (default: all)

main  → deck/index.html  from deck/slides/<ORDER>.html   (the 60-minute talk)
short → deck/short.html  from deck/short/<SHORT_ORDER>.html   (the 30-minute version)
Act files are concatenated in order; each holds a run of <section> slides. Both pages sit in deck/, so they
share vendor/, js/, css/ and ../data/.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECK = ROOT / "deck"
ORDER = ["act1", "act2", "act3", "dd1", "dd2", "dd3", "dd4", "act4", "repro", "beyond", "act5", "backup"]

# Manim clips as optional vertical sub-slides (press ↓) under the slide whose figure they animate.
CLIPS = {
    "s01": ("M5", "The ring contracts to one number", "data/F03.json, data/F04.json"),
    "s23": ("M1", "Column sweep against MinFill on a 12×12 grid", "data/M1_sweep.json, data/M1_minfill.json"),
    "s31": ("M2", "Nested dissection builds the separator tree", "data/F12.json, data/F14.json"),
    "s34": ("M3", "FlowCutter on the 7×7 grid", "data/F18.json"),
    "s38": ("M4", "Girvan–Newman's dendrogram becomes a contraction tree", "data/F20.json"),
}

SHORT_ORDER = ["intro", "graphs", "generators", "ranking", "close"]
SHORT_CLIPS = {
    "q01": CLIPS["s01"],
    "q11": CLIPS["s34"],
    "q12": CLIPS["s38"],
}

DECKS = {
    "main": ("slides", ORDER, CLIPS, "index.html"),
    "short": ("short", SHORT_ORDER, SHORT_CLIPS, "short.html"),
}


def clip_section(sid, clip, title, src):
    return f"""<section id="{sid}-clip" class="clip-slide" data-title="{title}">
  <video class="clip" data-autoplay muted playsinline controls preload="auto" src="media/{clip}.mp4" poster="media/{clip}.png"></video>
  <aside class="notes">Optional clip {clip} (Manim, manim/scenes.py), drawn from the same traces as the slide above: {src}. Press ↑ to return.</aside>
</section>"""


def attach_clips(html: str, clips: dict) -> str:
    for sid, (clip, title, src) in clips.items():
        m = re.search(rf'<section[^>]*\bid="{sid}"', html)
        if not m:
            continue
        start = m.start()
        end = html.index("</section>", start) + len("</section>")
        html = html[:start] + "<section>\n" + html[start:end] + "\n" + clip_section(sid, clip, title, src) + "\n</section>" + html[end:]
    return html


def build(name: str) -> None:
    folder, order, clips, out = DECKS[name]
    shell = (DECK / "shell.html").read_text()
    parts = []
    for part in order:
        f = DECK / folder / f"{part}.html"
        if f.exists():
            parts.append(f"<!-- ===== {part} ===== -->\n" + f.read_text())
    html = shell.replace("<!-- SLIDES -->", attach_clips("\n".join(parts), clips))
    (DECK / out).write_text(html)
    print(f"deck/{out}: {html.count('<section')} sections from {len(parts)} files")


def main(argv):
    which = argv[0] if argv else "all"
    for name in (DECKS if which == "all" else [which]):
        build(name)


if __name__ == "__main__":
    main(sys.argv[1:])
