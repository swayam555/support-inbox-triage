"""Build the review files locally and print one line per incoming message."""
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from triage import triage

ROOT = Path(__file__).resolve().parent


def run(source, output):
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    results = triage(data)
    payload = json.dumps(results, ensure_ascii=False, indent=2)
    stamp = datetime.fromisoformat(data["open_tickets_export"]["exported_at"])
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    html = template.replace("{{stamp}}", stamp.strftime("%d %b %Y, %H:%M"))
    html = html.replace("{{results}}", payload.replace("<", r"\u003c"))
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(payload + "\n", encoding="utf-8")
    page = output / "queue.html"
    page.write_text(html, encoding="utf-8")

    print("ID    Case  Ticket     Lane         Priority  Reason")
    for r in results:
        print(f"{r['id']:<5} {r['case_id']:<5} {r['ticket'] or '—':<10} "
              f"{r['lane']:<12} {r['priority']:<9} {r['reason']}")
    totals = Counter(r["lane"] for r in results)
    print("Messages:", " | ".join(f"{key} {totals[key]}" for key in ("person", "draft", "not_support")))
    print("Review page:", page.resolve())


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/client-inbox.json", ROOT / "out")
