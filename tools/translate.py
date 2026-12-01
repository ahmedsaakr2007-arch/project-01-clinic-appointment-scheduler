"""Build i18n-data.js: translate every UI string of the app into 19 languages.

    python tools/translate.py            (needs internet; run once after editing the UI texts)

Strings come from tools/strings.json (list of English texts). Existing
translations are kept, only new strings are sent to the free translate service.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "i18n-data.js")
STR = os.path.join(ROOT, "tools", "strings.json")
NAMES = {"en": "English", "ar": "العربية", "fa": "فارسی", "ur": "اردو", "ku": "کوردی", "he": "עברית", "tr": "Türkçe",
         "zh": "中文", "ja": "日本語", "ko": "한국어", "hi": "हिन्दी", "id": "Indonesia", "fr": "Français", "de": "Deutsch",
         "es": "Español", "it": "Italiano", "pt": "Português", "ru": "Русский", "nl": "Nederlands", "uk": "Українська"}
RTL = ["ar", "fa", "ur", "he", "ku"]
GCODE = {"zh": "zh-CN", "he": "iw", "ku": "ckb"}


def load_old():
    if not os.path.exists(OUT):
        return {}
    txt = open(OUT, encoding="utf-8").read()
    m = re.search(r'"data":\s*(\{.*\})\s*\};', txt, re.S)
    return json.loads(m.group(1)) if m else {}


def batch(texts, lang):
    """Translate many strings per request (newline separated) via the Chrome dictionary endpoint."""
    q = urllib.parse.urlencode({"client": "dict-chrome-ex", "sl": "en", "tl": GCODE.get(lang, lang), "q": "\n".join(texts)})
    url = "https://clients5.google.com/translate_a/t?" + q
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            out = (data[0] if isinstance(data[0], str) else data[0][0]).split("\n")
            return [o.strip() for o in out] if len(out) == len(texts) else None
        except Exception:
            time.sleep(3 * (attempt + 1))
    return None


def many(texts, lang, size=20):
    res = {}
    for i in range(0, len(texts), size):
        chunk = texts[i:i + size]
        out = batch(chunk, lang)
        if out is None:                      # fall back to one by one
            out = [(batch([t], lang) or [None])[0] for t in chunk]
        for t, o in zip(chunk, out):
            if o:
                res[t] = o
        time.sleep(1)
    return res


def save(data, strings):
    for lang in list(data):                # drop texts the UI no longer uses
        data[lang] = {k: v for k, v in data[lang].items() if k in strings}
    fr = os.path.join(ROOT, "tools", "fragments.json")
    frag = json.load(open(fr, encoding="utf-8")) if os.path.exists(fr) else []
    body = json.dumps({"names": NAMES, "rtl": RTL, "frag": frag}, ensure_ascii=False)[:-1]
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("window.I18N_DATA = %s, \"data\": %s};\n" % (body, json.dumps(data, ensure_ascii=False, separators=(",", ":"))))


def main():
    strings = sorted(set(json.load(open(STR, encoding="utf-8"))))
    sset = set(strings)
    data = load_old()
    langs = [l for l in NAMES if l != "en"]
    for lang in langs:
        data.setdefault(lang, {})
        todo = [t for t in strings if t not in data[lang]]
        if not todo:
            continue
        data[lang].update(many(todo, lang))
        save(data, sset)
        print(lang, "done", len(todo), flush=True)
    save(data, sset)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
