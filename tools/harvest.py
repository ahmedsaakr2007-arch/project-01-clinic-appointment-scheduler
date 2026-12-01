"""Collect every English UI text of the app into tools/strings.json (input of translate.py)."""
import glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OK = re.compile(r"^[A-Z][A-Za-z0-9 ,.'!?()/&%:+-]{1,110}$")
EXTRA = ["booked", "done", "cancelled", "paid", "unpaid", "void", "all", "cash", "card", "insurance", "female", "male", "active",
         "pending", "open", "closed", "free", "taken", "past", "system", "light", "dark", "Light", "Dark", "Follow my device"]


SKIP = {'ArrowDown', 'ArrowUp', 'Content-Type', 'Ctrl K', 'Enter', 'Escape', 'Esc', 'GET', 'POST', 'Application', 'English'}
PATH = re.compile(r'^[MLCHVZmlchvz][\d.-]')


def js_literals(path):
    src = open(path, encoding="utf-8").read()
    for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'", src):
        text = m.group(1).replace("\\'", "'")
        if OK.match(text) and not PATH.match(text) and text not in SKIP and not text.isupper() and "  " not in text:
            yield text.strip()


def py_messages():
    for path in glob.glob(os.path.join(ROOT, "logic", "*.py")):
        src = open(path, encoding="utf-8").read()
        for m in re.finditer(r'ValidationError\(\s*(f?)"((?:[^"\\]|\\.)*)"', src):
            if "{" not in m.group(2):
                yield m.group(2)


def main():
    out = set(EXTRA)
    for path in glob.glob(os.path.join(ROOT, "web", "app*.js")) + glob.glob(os.path.join(ROOT, "web", "pages*.js")) + [os.path.join(ROOT, "web", "kit.js")]:
        if os.path.exists(path):
            out.update(js_literals(path))
    out.update(py_messages())
    extra = os.path.join(ROOT, "tools", "extra_strings.json")
    if os.path.exists(extra):
        out.update(json.load(open(extra, encoding="utf-8")))
    html = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
    out.update(t.strip() for t in re.findall(r">([A-Z][^<>{}]{2,80})<", html))
    os.makedirs(os.path.join(ROOT, "tools"), exist_ok=True)
    json.dump(sorted(out), open(os.path.join(ROOT, "tools", "strings.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "strings")


if __name__ == "__main__":
    main()
