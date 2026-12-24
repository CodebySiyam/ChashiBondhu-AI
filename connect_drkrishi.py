"""Run once from the main ChashiBondhu-AI folder, after copying outlook_chat.py into src/chashibondhu/web/."""
from pathlib import Path

WEB = Path("src/chashibondhu/web")
JS_CARD = r'''  function outlookCard(c, d) {
    var m = MON[d.month - 1], model = d.source === "model", h = el("h5"); h.appendChild(icon("fa-calendar-days"));
    h.appendChild(tt((model ? "মাসিক অনুমান · " : "আগের বছরের গড় · ") + d.area.bn + " · " + m[0],
      (model ? "Monthly estimate · " : "Past average · ") + d.area.en + " · " + m[1])); c.appendChild(h);
    var ul = el("ul");
    function li(bn, en) { var x = el("li"); x.appendChild(tt(bn, en)); ul.appendChild(x); }
    li("গড় তাপমাত্রা " + bnDigits(d.t_mean) + "°C", "Average temperature " + d.t_mean + "°C");
    li("মোট বৃষ্টি " + bnDigits(Math.round(d.rain_mm)) + " mm", "Total rain " + Math.round(d.rain_mm) + " mm");
    li("আর্দ্রতা " + bnDigits(Math.round(d.rh)) + "%", "Humidity " + Math.round(d.rh) + "%");
    c.appendChild(ul); c.appendChild(el("p", "aic-tiny", "NASA POWER"));
  }
'''

EDITS = [
    (WEB / "drkrishi_tools.py", '    q = question or ""\n    out = []\n',
     '    q = question or ""\n    from chashibondhu.web import outlook_chat\n'
     '    if not has_image and outlook_chat.wants(q):\n        return ["outlook"]\n    out = []\n'),
    (Path("src/chashibondhu/assistant/drkrishi.py"), '    yield {"t": "start", "intents": intents}\n',
     '    yield {"t": "start", "intents": intents}\n    if "outlook" in intents:\n'
     '        from chashibondhu.web.outlook_chat import events\n        yield from events(q, area)\n        return\n'),
    (WEB / "static/ai_chat.js", '    else if (ev.kind === "climate") climateCard(c, ev.data);\n',
     '    else if (ev.kind === "climate") climateCard(c, ev.data);\n'
     '    else if (ev.kind === "outlook") outlookCard(c, ev.data);\n'),
    (WEB / "static/ai_chat.js", "  function climateCard(c, d) {\n", JS_CARD + "  function climateCard(c, d) {\n"),
    (WEB / "templates/ai/chat.html", "/static/ai_chat.js?v=4", "/static/ai_chat.js?v=5"),
]

files = {}
for path, old, new in EDITS:
    text = files.get(path) or path.read_text(encoding="utf-8")
    if new not in text:
        assert text.count(old) == 1, f"{path}: expected text not found, nothing was changed"
        text = text.replace(old, new)
    files[path] = text
for path, text in files.items():
    path.write_text(text, encoding="utf-8", newline="\n")
    print("updated", path)
