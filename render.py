#!/usr/bin/env python3
"""Rebuild index.html (the download page) and appcast.xml (Sparkle's update feed) from builds.json.

builds.json is a list, newest first. Each build:
  {"version": "0.1.0", "build": "20261202.1108", "date": "2026-12-02T11:10:00-06:00", "url": ".../Ripe-....dmg",
   "length": 8169072, "edSignature": "...", "minimumSystemVersion": "27.0", "notes": ["line", ...]}

Usage: render.py                 rebuild both files
       render.py add <json>      put one build at the top of builds.json, then rebuild
"""
import email.utils, html, json, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
FEED = "https://claycarson.github.io/ripe-releases/appcast.xml"


def load():
    return json.loads((HERE / "builds.json").read_text())


def when(b):
    return datetime.fromisoformat(b["date"])


def appcast(builds):
    items = []
    for b in builds:
        notes = "".join(f"<li>{html.escape(n)}</li>" for n in b.get("notes", []))
        items.append(f"""    <item>
      <title>Ripe {b['version']} ({b['build']})</title>
      <pubDate>{email.utils.format_datetime(when(b))}</pubDate>
      <sparkle:version>{b['build']}</sparkle:version>
      <sparkle:shortVersionString>{b['version']}</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>{b['minimumSystemVersion']}</sparkle:minimumSystemVersion>
      <description><![CDATA[<ul>{notes}</ul>]]></description>
      <enclosure url="{html.escape(b['url'])}" length="{b['length']}" type="application/octet-stream"
                 sparkle:edSignature="{b['edSignature']}"/>
    </item>""")
    return f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
  <channel>
    <title>Ripe for Mac</title>
    <link>{FEED}</link>
{chr(10).join(items)}
  </channel>
</rss>
"""


def notes_html(b):
    lines = b.get("notes", [])
    if not lines:
        return ""
    lis = "".join(f"<li>{html.escape(n)}</li>" for n in lines)
    return f'<ul class="mt-3 list-disc space-y-1 pl-5 text-sm text-ink-muted">{lis}</ul>'


def page(builds):
    head = (HERE / "head.html").read_text()
    if builds:
        latest = builds[0]
        mb = latest["length"] / 1_000_000
        hero = f"""
    <section class="mt-10 rounded-2xl border border-border p-6">
      <p class="text-sm text-ink-muted">Latest build · {when(latest).strftime('%B %-d, %Y')}</p>
      <h2 class="mt-1 text-2xl font-semibold tracking-tight">Ripe {latest['version']}
        <span class="text-ink-muted font-normal">({latest['build']})</span></h2>
      <a href="{html.escape(latest['url'])}"
         class="mt-5 inline-block rounded-pill bg-accent px-5 py-2.5 text-sm font-medium text-accent-fg transition hover:bg-accent-hover">
        Download for Mac · {mb:.1f} MB</a>
      {notes_html(latest)}
    </section>"""
    else:
        hero = '<p class="mt-10 text-ink-muted">No builds yet.</p>'
    older = "".join(f"""
        <li class="flex items-baseline justify-between gap-4 py-3">
          <span>Ripe {b['version']} <span class="text-ink-muted">({b['build']})</span></span>
          <a class="text-sm text-accent hover:underline" href="{html.escape(b['url'])}">{when(b).strftime('%b %-d, %Y')}</a>
        </li>""" for b in builds[1:])
    older_section = f"""
    <section class="mt-12">
      <h3 class="text-sm font-semibold text-ink-muted">Earlier builds</h3>
      <ul class="mt-2 divide-y divide-border">{older}
      </ul>
    </section>""" if older else ""
    return f"""{head}
</head>
<body class="min-h-dvh bg-surface text-ink">
  <main class="mx-auto max-w-2xl px-4 py-16 sm:px-6">
    <h1 class="text-3xl font-semibold tracking-tight">Ripe for Mac</h1>
    <p class="mt-3 text-ink-muted">A Things-style app over Apple Reminders. These are test builds for friends:
      they need macOS 27, and Ripe edits your real Reminders.</p>
{hero}

    <section class="mt-12">
      <h3 class="text-sm font-semibold text-ink-muted">Installing</h3>
      <ol class="mt-2 list-decimal space-y-1 pl-5 text-sm">
        <li>Open the DMG and drag Ripe to Applications.</li>
        <li>Open Ripe and allow Reminders when it asks.</li>
        <li>After that, Ripe updates itself: when a new build is out, the corner of the window says
          <strong>Update</strong>. Click it to install.</li>
      </ol>
    </section>
{older_section}
  </main>
</body>
</html>
"""


def main():
    builds = load()
    if len(sys.argv) > 2 and sys.argv[1] == "add":
        new = json.loads(sys.argv[2])
        builds = [new] + [b for b in builds if b["build"] != new["build"]]
        (HERE / "builds.json").write_text(json.dumps(builds, indent=1) + "\n")
    (HERE / "appcast.xml").write_text(appcast(builds))
    (HERE / "index.html").write_text(page(builds))


if __name__ == "__main__":
    main()
