"""Verify the real contact destination and studio links in the public bundle."""
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '_site'
BASE = 'https://elusionworks.com/'
url = json.loads((ROOT / 'site.config.json').read_text())['contactUrl']


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
        self.footer_links = []
        self.in_footer = False

    def handle_starttag(self, tag, attrs):
        if tag == 'footer':
            self.in_footer = True
        if tag == 'a':
            href = dict(attrs).get('href', '')
            self.hrefs.append(href)
            if self.in_footer:
                self.footer_links.append(href)

    def handle_endtag(self, tag):
        if tag == 'footer':
            self.in_footer = False


primary = [
    'index.html', '404.html', 'about/index.html', 'contact/index.html',
    'privacy.html', 'demos/index.html', 'creative-radar/index.html',
    'remix-relay/index.html', 'design-notes/index.html',
    'demos/last-cartridge/index.html', 'demos/nexus-aetherial/index.html',
    'demos/solar-system/index.html',
]
primary.extend(p.relative_to(OUT).as_posix() for p in (OUT / 'experiments').rglob('index.html'))
studio_links = {BASE + path for path in ('about/', 'contact/', 'privacy.html')}
for name in primary:
    source = (OUT / name).read_text(encoding='utf-8')
    assert '{{CONTACT_URL}}' not in source, name
    links = Links()
    links.feed(source)
    footer_links = {urljoin(BASE + name, href) for href in links.footer_links}
    assert studio_links <= footer_links, (name, 'missing About, Contact or Privacy footer link')
    if name == 'contact/index.html':
        assert url in links.hrefs, 'Configured contact destination missing'
for name in ['security.txt', '.well-known/security.txt']:
    assert f'Contact: {url}' in (OUT / name).read_text().splitlines(), name
assert (OUT / 'security.txt').read_bytes() == (OUT / '.well-known/security.txt').read_bytes()
assert not (OUT / 'site.config.json').exists(), 'Source configuration must not be published separately'
print(f'Contact contract passed: {len(primary)} studio footers and a single configured contact destination')
