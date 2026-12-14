"""Build the playable page by inserting a topic's JSON into the template.

Usage: python build.py data/topic1-pace-and-safety.json web/template.html dist/index.html
"""
import json
import pathlib
import sys

data_path, template_path, out_path = sys.argv[1:4]
data = json.loads(pathlib.Path(data_path).read_text())
# Escape "</" so data can never close the script tag.
blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
html = pathlib.Path(template_path).read_text().replace("/*DATA*/", blob)
out = pathlib.Path(out_path)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html)
print(f"wrote {out} ({len(html):,} bytes)")
