#!/usr/bin/env python3
"""Connect the Jamestown static public site to A Closer Walk Ministries."""
from pathlib import Path
import hashlib, os, re, sys, tempfile
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent.parent
MARKETING='https://acloserwalk.org/jamestown/'
APP_CARD='''<article class="app-card" id="app-jamestown">
                <div class="art-panel"><img alt="The Jamestown Mysteries original title screen" loading="lazy" src="/jamestown/images/title.webp" style="width:100%;max-width:440px;height:auto;aspect-ratio:auto;object-fit:contain;border-radius:12px" /></div>
                <div class="app-copy">
                    <p class="eyebrow">MYSTERY &amp; DISCOVERY</p>
                    <h2>The Jamestown Mysteries</h2>
                    <p class="subtitle">An original investigation adventure by ACW Digital</p>
                    <p>What happened? That's for <em>YOU</em> to discover! Investigate 25 original mysteries, examine evidence, interview witnesses and uncover truth and wisdom through Scripture.</p>
                    <ul><li>25 cases across five collections</li><li>Three difficulty levels</li><li>Voiced interviews, evidence and case notebooks</li><li>Trophies and milestone certificates</li></ul>
                    <p class="status">Preparing for App Store release</p>
                    <div class="actions"><a class="button" href="/jamestown/">Explore The Jamestown Mysteries →</a><a class="text-link" href="/jamestown/privacy/">Privacy policy</a><a class="text-link" href="/jamestown/support/">Support</a></div>
                </div>
            </article>'''
SUPPORT_CARD='''<article class="card" id="jamestown"><img alt="The Jamestown Mysteries title screen" class="app-logo" loading="lazy" src="/jamestown/images/title.webp" style="width:100%;max-width:230px;height:auto;object-fit:contain;border-radius:8px"/><h3>The Jamestown Mysteries</h3><p class="subtitle">Mystery &amp; Discovery</p><p>Help with investigations, voices and music, case notebooks, saved progress, trophies and certificates.</p><a href="/jamestown/support/">Game support →</a> · <a href="/jamestown/privacy/">Privacy policy</a></article>'''
APP_OLD="Explore Faith-Trails, Bible Crossword, What Does the Bible Say?, and 365 Days With God: four Scripture-centered Bible apps for iPhone and iPad."
APP_NEW="Explore Faith-Trails, Bible Crossword, What Does the Bible Say?, 365 Days With God and The Jamestown Mysteries: apps and games for iPhone and iPad."
SUP_OLD="Get help with Faith-Trails, Bible Crossword, What Does the Bible Say?, and 365 Days With God. Find app support, common questions and contact information."
SUP_NEW="Get help with Faith-Trails, Bible Crossword, What Does the Bible Say?, 365 Days With God and The Jamestown Mysteries. Find app support and contact information."

def insert_after_card(t,old_id,new_id,card):
    if re.search(r'\bid=["\']'+re.escape(new_id)+r'["\']',t):return t
    matches=list(re.finditer(r'<article\b(?=[^>]*\bid=["\']'+re.escape(old_id)+r'["\'])[^>]*>.*?</article>',t,re.S))
    if len(matches)!=1:raise ValueError(f"Expected one app card {old_id}; stopped to preserve website edits.")
    i=matches[0].end()
    return t[:i]+"\n            "+card+t[i:]

def patch_apps(t):
    return insert_after_card(t,"app-4","app-jamestown",APP_CARD).replace(APP_OLD,APP_NEW).replace("Explore our family of Scripture-centered apps, created with faith and purpose.","Explore our family of Scripture-centered apps and mystery adventures, created with faith and purpose.")

def patch_support(t):
    t=insert_after_card(t,"365dayswithgod","jamestown",SUPPORT_CARD).replace(SUP_OLD,SUP_NEW)
    # Add the Jamestown support route in the shared support navigation.
    nav='<a href="/jamestown/support/">The Jamestown Mysteries</a>'
    target='<a href="/">Ministry Home</a>'
    if nav not in t and target in t:t=t.replace(target,nav+target,1)
    t=t.replace('<a href="/365dayswithgod/privacy/">365 Days With God</a>.</p></details>','<a href="/365dayswithgod/privacy/">365 Days With God</a> · <a href="/jamestown/privacy/">The Jamestown Mysteries</a>.</p></details>')
    footer='<a href="/jamestown/privacy/">Jamestown Privacy</a>'
    target='<a href="/365dayswithgod/privacy/">365 Days With God Privacy</a>'
    if footer not in t and target in t:t=t.replace(target,target+footer,1)
    return t

def patch_sitemap(t):
    ns={"s":"http://www.sitemaps.org/schemas/sitemap/0.9"}
    root=ET.fromstring(t)
    have={e.text for e in root.findall("s:url/s:loc",ns)}
    links=[MARKETING,MARKETING+"privacy/",MARKETING+"support/"]
    extra="".join("  <url>\n    <loc>"+url+"</loc>\n  </url>\n" for url in links if url not in have)
    if extra:
        if t.count("</urlset>")!=1:raise ValueError("Unexpected sitemap structure.")
        t=t.replace("</urlset>",extra+"</urlset>",1)
    ET.fromstring(t)
    return t

def atomic(p,raw):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=".acw-tjm-")
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main(root=ROOT):
    for rel in ("jamestown/index.html","jamestown/privacy/index.html","jamestown/support/index.html","jamestown/style.css","jamestown/images/title.webp"):
        if not (root/rel).is_file():raise ValueError(f"Missing {rel}. Extract entire ZIP into the ministry website project first.")
    planned=[]
    for rel,fn in [("apps.html",patch_apps),("support/index.html",patch_support),("sitemap.xml",patch_sitemap)]:
        p=root/rel;old=p.read_bytes()
        t=old.decode("utf-8").replace("\r\n","\n")
        result=fn(t)
        if b"\r\n" in old:result=result.replace("\n","\r\n")
        new=result.encode("utf-8")
        if old!=new:planned.append((p,old,new))
    backup=root/".acw-jamestown-ministry-backup"
    if planned:atomic(backup/".gitignore",b"*\n")
    for p,old,new in planned:
        b=backup/p.relative_to(root)
        b=b.with_name(b.name+"."+hashlib.sha256(old).hexdigest()[:16]+".bak")
        if b.exists() and b.read_bytes()!=old:raise ValueError("Backup conflict")
        if not b.exists():atomic(b,old)
        if p.read_bytes()!=old:raise ValueError("Source changed while preparing update.")
    applied=[]
    try:
        for p,old,new in planned:applied.append((p,old));atomic(p,new)
    except (OSError,KeyboardInterrupt):
        for p,old in reversed(applied):atomic(p,old)
        raise
    print("Jamestown added to Apps & Games, App Support, and sitemap.")
    print("Marketing:",MARKETING)
    print("Privacy:  ",MARKETING+"privacy/")
    print("Support:  ",MARKETING+"support/")
    print("Commit and push the ministry website to GitHub Pages; verify all 3 public URLs after deployment.")
    return 0
if __name__=="__main__":
    try:sys.exit(main())
    except (OSError,ValueError,UnicodeError,ET.ParseError) as e:
        print("Stopped:",e);sys.exit(1)
