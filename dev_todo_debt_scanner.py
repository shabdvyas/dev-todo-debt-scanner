"""Dev TODO Debt Scanner."""
import re, argparse, os
from dataclasses import dataclass, field
from collections import Counter

def print_header(title):
    """Print a clear section header."""
    line = "=" * max(40, len(title) + 4)
    print(line); print(f"  {title}"); print(line)

def format_table(headers, rows):
    """Return an aligned plain-text table."""
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    def fmt(row):
        return " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(row))
    sep = "-+-".join("-" * w for w in widths)
    return "\n".join([fmt(headers), sep] + [fmt(r) for r in rows])

def bar(value, maximum, width=24):
    """Return a text progress bar."""
    if maximum <= 0:
        return "[" + "-" * width + "]"
    filled = int(round(width * min(value, maximum) / maximum))
    return "[" + "#" * filled + "-" * (width - filled) + "]"

def clamp(value, low, high):
    return max(low, min(high, value))

def mean(values):
    return sum(values)/len(values) if values else 0.0

def median(values):
    if not values: return 0.0
    s=sorted(values); n=len(s)
    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2

def percentage(part, whole):
    return round(100*part/whole,1) if whole else 0.0

def chunked(items, size):
    """Yield successive chunks of a sequence."""
    for i in range(0, len(items), size):
        yield items[i:i+size]

def dedupe(items):
    """Remove duplicates while preserving order."""
    seen=set(); out=[]
    for item in items:
        if item not in seen:
            seen.add(item); out.append(item)
    return out

def word_wrap(text, width=72):
    """Wrap text to a maximum width without breaking words."""
    lines=[]; current=""
    for word in text.split():
        if len(current)+len(word)+1>width and current:
            lines.append(current); current=word
        else:
            current=(current+" "+word).strip()
    if current: lines.append(current)
    return lines

def pluralise(count, singular, plural=None):
    return singular if count==1 else (plural or singular+"s")

def safe_divide(a, b, default=0.0):
    return a/b if b else default

def summarise_numbers(values):
    """Return count/min/max/mean/median for a numeric list."""
    if not values: return {"count":0}
    return {"count":len(values),"min":min(values),"max":max(values),
            "mean":round(mean(values),2),"median":median(values)}

WEIGHTS={"FIXME":10,"HACK":8,"XXX":7,"TODO":5,"NOTE":1}
PATTERN=re.compile(r"\b(TODO|FIXME|HACK|XXX|NOTE)\b(?:\(([^)]+)\))?\s*:?\s*(.*)",re.I)

@dataclass
class Marker:
    kind:str; owner:str; text:str; source:str; line:int; priority:int=2
    @property
    def score(self): return WEIGHTS[self.kind]*(4-self.priority)

@dataclass
class Report:
    markers:list=field(default_factory=list)
    @property
    def total_score(self): return sum(m.score for m in self.markers)
    def by_kind(self): return Counter(m.kind for m in self.markers)
    def by_owner(self): return Counter(m.owner for m in self.markers)
    def by_file(self):
        c=Counter()
        for m in self.markers: c[m.source]+=m.score
        return c.most_common()

def priority_of(text):
    t=text.lower()
    if any(w in t for w in ["urgent","critical","security","crash","p0"]): return 1
    if any(w in t for w in ["later","someday","nice","p3"]): return 3
    return 2

def scan_text(text,source="sample.py"):
    out=[]
    for i,line in enumerate(text.splitlines(),1):
        m=PATTERN.search(line)
        if m:
            kind=m.group(1).upper(); owner=(m.group(2) or "unassigned").strip()
            body=m.group(3).strip() or "(no description)"
            out.append(Marker(kind,owner,body,source,i,priority_of(body)))
    return out

def scan_folder(folder):
    markers=[]
    for root,dirs,files in os.walk(folder):
        dirs[:]=[d for d in dirs if d not in {".git","__pycache__","node_modules"}]
        for fn in files:
            if fn.endswith((".py",".js",".ts",".md",".java",".go")):
                path=os.path.join(root,fn)
                try: markers+=scan_text(open(path,encoding="utf-8",errors="ignore").read(),path)
                except OSError: pass
    return Report(markers)

SAMPLES={
 "app.py":"# TODO(shabd): add login rate limit\n# FIXME: crash on empty cart - urgent\nx=1  # NOTE: keep simple\n",
 "game.py":"# HACK(ritik): fake physics until engine ready\n# TODO: add sound later, nice to have\n# XXX security token in log\n",
 "site.py":"# TODO(shabd): compress hero images\n# FIXME(shabd): mobile menu overlaps cart\n",
}

# --- Reporting helpers ---------------------------------------------------
def to_markdown_table(headers, rows):
    """Render rows as a GitHub-flavoured Markdown table."""
    head = "| " + " | ".join(str(h) for h in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join([head, sep] + body)

def bullet_list(items, marker="-"):
    """Return items as a simple bullet list."""
    return "\n".join(f"{marker} {item}" for item in items)

def numbered_list(items):
    """Return items as a numbered list."""
    return "\n".join(f"{i}. {item}" for i, item in enumerate(items, 1))

def truncate(text, width=60, suffix="..."):
    """Shorten text to width characters, adding a suffix if cut."""
    text = str(text)
    if len(text) <= width:
        return text
    return text[: max(0, width - len(suffix))].rstrip() + suffix

def rating_label(score, maximum=100):
    """Convert a numeric score into a short quality label."""
    pct = percentage(score, maximum)
    if pct >= 90:
        return "excellent"
    if pct >= 75:
        return "good"
    if pct >= 55:
        return "fair"
    return "needs work"

def demo():
    print_header("Dev TODO Debt Scanner")
    markers=[]
    for name,text in SAMPLES.items(): markers+=scan_text(text,name)
    r=Report(markers)
    rows=[[m.kind,m.owner,m.source,m.line,m.priority,m.score,m.text[:42]] for m in sorted(markers,key=lambda x:-x.score)]
    print(format_table(["Kind","Owner","File","Line","Pri","Score","Text"],rows))
    print("\nBy kind:",dict(r.by_kind())); print("By owner:",dict(r.by_owner()))
    print("Debt by file:",r.by_file()); print("Total debt score:",r.total_score,bar(r.total_score,200))
    print("Verdict:","Pay down FIXME items first" if r.by_kind().get("FIXME") else "Healthy")
def main():
    p=argparse.ArgumentParser(); p.add_argument("--folder"); a=p.parse_args()
    if a.folder:
        r=scan_folder(a.folder); print(len(r.markers),"markers, score",r.total_score)
    else: demo()
if __name__=="__main__": main()
