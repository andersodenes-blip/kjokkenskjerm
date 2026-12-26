#!/usr/bin/env python3
"""Bygger kjokken.py: server.py med nettsidene bakt inn som base64."""
import base64, datetime, os, zoneinfo
d = os.path.dirname(os.path.abspath(__file__))
version = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Oslo")).strftime("%d.%m.%Y kl. %H:%M:%S")
py = open(os.path.join(d, "src/server.py"), encoding="utf-8").read()
for tag, name in (("@@INDEX@@", "index.html"), ("@@ADMIN@@", "admin.html"), ("@@LYTT@@", "lytt.html")):
    py = py.replace(tag, base64.b64encode(open(os.path.join(d, "src", name), "rb").read().replace(b"@@VERSION@@", version.encode())).decode())
py = py.replace("@@VERSION@@", version)
open(os.path.join(d, "kjokken.py"), "w", encoding="utf-8").write(py)
print("kjokken.py", len(py))
