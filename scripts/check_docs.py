"""Check local Markdown links in active product guides (not research URLs)."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
count = 0
for src in (root / ".github/README.md", root / "START-HERE.md", root / "docs/USAGE.md"):
    for link in re.findall(r"\]\(([^ )]+)\)", src.read_text(encoding="utf-8")):
        if "://" in link or link.startswith("#"):
            continue
        target = (src.parent / link.partition("#")[0]).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise SystemExit(f"{src.relative_to(root)}: broken local link {link}")
        count += 1
print(f"Verified {count} local product-document links")
