"""One allowlisted static assembly used by Pages and launch CI. No server needed."""
from datetime import date
from pathlib import Path
from html import escape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import json, re, shutil, subprocess, sys, uuid
import xml.etree.ElementTree as ET
from studio_activity import load_activity, render_activity

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '_site'
BASE = 'https://elusionworks.com/'
if OUT.exists():
    archive = ROOT / '.local' / ('build-preimage-' + uuid.uuid4().hex)
    archive.parent.mkdir(exist_ok=True)
    OUT.rename(archive)
OUT.mkdir()
for name in ['privacy.html','index.html','styles.css','showcase-pages.css','app.js','cursor.js','404.html','robots.txt','llms.txt','security.txt','CNAME','cross-site-nav.js','cabinet.js','editorial-age.js']:
    shutil.copy2(ROOT / name, OUT / name)
# No demo page loads Markdown. Keep the bundled third-party licence only;
# working notes stay in source and are never part of the public demo bundle.
PUBLIC_DEMO_MARKDOWN = {'orbit-census/vendor/satellite/LICENSE.md'}
def ignore_demo_notes(directory, names):
    ignored = {'demo-card-snippet.html'} if Path(directory).name == 'solar-system' else set()
    ignored.update(shutil.ignore_patterns('tools','__pycache__','*.pyc','.env','.env.*')(directory, names))
    ignored.update(name for name in names if name.lower().endswith('.md')
                   and (Path(directory) / name).relative_to(ROOT / 'demos').as_posix() not in PUBLIC_DEMO_MARKDOWN)
    return ignored

for name in ['assets','styles','about','contact','experiments','creative-radar','remix-relay','design-notes','demos']:
    ignore = ignore_demo_notes if name == 'demos' else shutil.ignore_patterns('tools','__pycache__','*.pyc','.env','.env.*')
    shutil.copytree(ROOT / name, OUT / name, ignore=ignore)
(OUT / 'data').mkdir()
for name in ['estate.js','feed.json']: shutil.copy2(ROOT / 'data' / name, OUT / 'data' / name)
activity = load_activity()
(OUT / 'data/studio-activity.json').write_text(
    json.dumps({"latestActivity": activity[0]["timestamp"], "items": activity}, ensure_ascii=False, indent=2) + "\n",
    encoding='utf-8',
)
# One configured public destination, retained until its replacement is verified.
config = json.loads((ROOT / 'site.config.json').read_text(encoding='utf-8'))
contact = config['contactUrl']
parsed = urlparse(contact)
assert parsed.scheme in ['https','mailto'] and parsed.path, 'Contact must be an HTTPS or mailto destination'
assert not any(c in contact for c in ['"', "'", '<', '>', '\r', '\n']), 'Unsafe contact destination'
if parsed.scheme == 'https': assert parsed.netloc and not parsed.username and not parsed.password, 'Invalid HTTPS contact destination'
else: assert '@' in parsed.path and not parsed.query and not parsed.fragment, 'Invalid email destination'
goatcounter = config.get('goatcounterSite', '')
assert isinstance(goatcounter, str) and (
    not goatcounter or re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', goatcounter)
), 'GoatCounter must be a site code, without a scheme or domain'
analytics_endpoint = f'https://{goatcounter}.goatcounter.com/count'
analytics_script = (
    f'<script async src="https://gc.zgo.at/count.js" data-goatcounter="{analytics_endpoint}"></script>'
    if goatcounter else ''
)
analytics_notice = (
    'The studio uses GoatCounter to understand how often its main pages are visited. '
    'It counts page paths, referrers, browser and device information in aggregate. '
    'GoatCounter receives your IP address to process the request. Its aggregate reporting '
    'does not store IP addresses, set visitor cookies or use browser storage. '
    'See the <a href="https://www.goatcounter.com/help/privacy">GoatCounter privacy policy</a>.'
    if goatcounter else 'The studio currently collects no page-view analytics.'
)
analytics_hosts = (
    '<li><code data-privacy-host="gc.zgo.at">gc.zgo.at</code>: GoatCounter analytics script.</li>\n'
    f'    <li><code data-privacy-host="{goatcounter}.goatcounter.com">{goatcounter}.goatcounter.com</code>: '
    'GoatCounter page-view endpoint.</li>'
    if goatcounter else ''
)
analytics_navigation = (
    '<li><code data-privacy-navigation="www.goatcounter.com">www.goatcounter.com</code></li>'
    if goatcounter else ''
)
for page in OUT.rglob('*.html'):
    text = page.read_text(encoding='utf-8-sig').replace('{{CONTACT_URL}}', escape(contact, quote=True))
    if page == OUT / 'index.html':
        marker = '<!-- studio activity -->'
        assert text.count(marker) == 1, 'Homepage must have one studio activity slot'
        text = text.replace(marker, render_activity(activity))
    if '<!-- studio analytics -->' in text:
        if goatcounter:
            policy = "script-src 'self'; connect-src 'self';"
            assert policy in text, f'Missing studio analytics CSP directives in {page.name}'
            text = text.replace(policy, f"script-src 'self' https://gc.zgo.at; connect-src 'self' {analytics_endpoint};", 1)
        text = text.replace('<!-- studio analytics -->', analytics_script)
    if page == OUT / 'privacy.html':
        text = (text.replace('{{ANALYTICS_NOTICE}}', analytics_notice)
                .replace('<!-- analytics resource hosts -->', analytics_hosts)
                .replace('<!-- analytics navigation hosts -->', analytics_navigation))
    page.write_text(text, encoding='utf-8', newline='\n')
text = (OUT/'security.txt').read_text().replace('{{CONTACT_URL}}', contact)
(OUT/'security.txt').write_text(text, encoding='utf-8', newline='\n')
(OUT/'.well-known').mkdir()
(OUT/'.well-known/security.txt').write_text(text, encoding='utf-8', newline='\n')

class Head(HTMLParser):
    def __init__(self):
        super().__init__(); self.meta={}; self.title=''; self.in_title=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='meta': self.meta[a.get('name',a.get('property'))]=a.get('content','')
        if tag=='title': self.in_title=True
    def handle_endtag(self,tag):
        if tag=='title': self.in_title=False
    def handle_data(self,data):
        if self.in_title: self.title+=data
urls=[]
for p in sorted(OUT.rglob('*.html')):
    s=p.read_text(encoding='utf-8-sig'); h=Head();h.feed(s)
    rel=p.relative_to(OUT).as_posix();url=BASE+(rel[:-10] if rel.endswith('index.html') else rel)
    if 'referrer' not in h.meta:
        s=re.sub(r'</head>', '<meta name="referrer" content="strict-origin-when-cross-origin" /></head>',s,count=1,flags=re.I)
        p.write_text(s,encoding='utf-8',newline='\n')
    if 'noindex' in h.meta.get('robots','').lower(): continue
    urls.append(url)
    description=h.meta.get('description') or f'{h.title.strip()} - an Elusion Works interactive project. Explore the demo and its controls.'
    # Replace each contract tag once, preserving all unrelated head/body content.
    s=re.sub(r'<link\b[^>]*rel=["\']canonical["\'][^>]*>', '',s,flags=re.I)
    s=re.sub(r'<link\b(?=[^>]*type=["\']application/rss\+xml["\'])[^>]*>', '',s,flags=re.I)
    tags=[f'<link rel="canonical" href="{escape(url,quote=True)}" />',f'<link rel="alternate" type="application/rss+xml" title="Elusion Works projects" href="{BASE}feed.xml" />']
    meta={'description':description,'og:title':h.meta.get('og:title') or h.title,'og:description':description,'og:url':url,'og:type':h.meta.get('og:type') or 'website','og:image':BASE+'assets/og-card.png','og:image:type':'image/png','twitter:card':'summary_large_image','twitter:image':BASE+'assets/og-card.png'}
    for key,value in meta.items():
        s=re.sub(r'<meta\b[^>]*(?:name|property)=["\']'+re.escape(key)+r'["\'][^>]*>','',s,flags=re.I)
        tags.append(f'<meta {"property" if key.startswith("og:") else "name"}="{key}" content="{escape(value,quote=True)}" />')
    blocks=re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>([\s\S]*?)</script>',s,flags=re.I)
    if not blocks:
        schema={'@context':'https://schema.org','@type':'CreativeWork','name':h.title,'description':description,'url':url,'isPartOf':{'@id':BASE+'#website'}}
        tags.append('<script type="application/ld+json">'+json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')+'</script>')
    elif len(blocks)>1:
        graph=[];seen=set()
        for block in blocks:
            obj=json.loads(block)
            for entry in obj.get('@graph',[obj]):
                key=json.dumps(entry,sort_keys=True)
                if key not in seen: graph.append(entry);seen.add(key)
        s=re.sub(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>[\s\S]*?</script>','',s,flags=re.I)
        tags.append('<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@graph':graph},ensure_ascii=False).replace('<','\\u003c')+'</script>')
    s=re.sub(r'</head>',lambda m:'\n'+'\n'.join(tags)+'\n</head>',s,count=1,flags=re.I)
    p.write_text(s,encoding='utf-8',newline='\n')
# The tracked sitemap holds editorial dates, independent of checkout/deploy time.
sitemap = ET.parse(ROOT / 'sitemap.xml')
last_modified = {}
for entry in sitemap.findall('.//{*}url'):
    location = entry.findtext('{*}loc')
    value = entry.findtext('{*}lastmod')
    assert location and location not in last_modified, 'Missing or duplicate sitemap URL'
    assert value and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value), f'Missing sitemap date for {location}'
    assert date.fromisoformat(value) <= date.today(), f'Future sitemap date for {location}'
    last_modified[location] = value
assert set(last_modified) == set(urls), 'Add or remove sitemap entries to match the indexable routes'
entries = ''.join(f'<url><loc>{escape(url)}</loc><lastmod>{last_modified[url]}</lastmod></url>\n' for url in urls)
(OUT / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + entries + '</urlset>\n', encoding='utf-8', newline='\n')

subprocess.run(['node',str(ROOT/'scripts/prepare-demo-csp.mjs')],check=True)
subprocess.run(['node',str(ROOT/'scripts/check-privacy-hosts.mjs'),str(OUT)],check=True)
subprocess.run([sys.executable,str(ROOT/'scripts/build-rss.py'),'--output',str(OUT/'feed.xml')],check=True)
subprocess.run([sys.executable,str(ROOT/'scripts/check-launch-seo.py')],check=True)
subprocess.run([sys.executable,str(ROOT/'scripts/check-contact.py')],check=True)
subprocess.run([sys.executable,str(ROOT/'scripts/check-html.py')],check=True)
assert not (OUT/'scripts').exists()
print(f'Built {len(urls)} indexable routes from one Pages/CI assembly')
