"""Build an offline report from a takeaway and pairs of headings and details."""
import sys
from html import escape


def build(summary, action, *sections):
    if len(sections) < 2 or len(sections) % 2:
        raise ValueError("Give each heading a matching detail.")
    yield """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{color-scheme:light dark}
body{font:18px/1.5 system-ui,sans-serif;max-width:38rem;margin:6vh auto;padding:0 1rem;overflow-wrap:anywhere}
h1{font-size:1.5rem;line-height:1.25}
details{border-top:1px solid #888;padding:.6rem 0}
summary{cursor:pointer;font-weight:600;padding:.4rem 0}
p{white-space:pre-wrap;margin:.4rem 0}
</style>"""
    yield f"<title>{escape(summary)}</title><h1>{escape(summary)}</h1>"
    yield f"<p>{escape(action)}</p>"
    for title, body in zip(sections[::2], sections[1::2]):
        yield f"<details><summary>{escape(title)}</summary><p>{escape(body)}</p></details>"
    yield "</html>"


if __name__ == "__main__":
    if len(sys.argv) < 6 or len(sys.argv) % 2 != 0:
        sys.exit("Usage: report.py FILE TAKEAWAY ACTION HEADING DETAIL [HEADING DETAIL ...]")
    with open(sys.argv[1], "x", encoding="utf-8") as output:
        print(*build(*sys.argv[2:]), sep="\n", file=output)
