#!/usr/bin/env python3
"""Generate the public arcade catalog from Exploding Pie Studios' itch profile."""
import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'https://explodingpiestudios.itch.io/'
OUTPUT = ROOT / 'itch-catalog.js'
VOID = set('area base br col embed hr img input link meta param source track wbr'.split())
PALETTES = [
    ('#a83d31','#351914','#ffe3ce'),
    ('#b57932','#422a17','#fff0c5'),
    ('#267b70','#12352d','#dcfff3'),
    ('#417ba0','#192e43','#e1f5ff'),
    ('#8b5677','#392238','#ffe7f3'),
    ('#8b873d','#38351c','#ffffd2'),
]

class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []
    def has(self, name):
        return name in (self.attrs.get('class') or '').split()
    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()
    def text(self):
        return ' '.join(' '.join(c.text() if isinstance(c, Node) else c for c in self.children).split())

class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break
    def handle_data(self, data):
        self.stack[-1].children.append(data)

def project_url(href):
    try:
        u = urlsplit(urljoin(PROFILE, href or ''))
        if u.scheme == 'https' and u.netloc == urlsplit(PROFILE).netloc and re.fullmatch(r'/[a-zA-Z0-9_-]+/?',u.path):
            return PROFILE.rstrip('/') + u.path.rstrip('/')
    except ValueError:
        pass
    return None

def artwork(src):
    try:
        u = urlsplit(urljoin(PROFILE, src or ''))
        if u.scheme == 'https' and u.netloc == 'img.itch.zone':
            return u.geturl()
    except ValueError:
        pass
    return None

def parse_profile(html):
    tree = Tree()
    tree.feed(html)
    cells = [n for n in tree.root.walk() if n.has('game_cell')]
    games, seen, seen_ids = [], set(), set()
    for cell in cells:
        nodes = list(cell.walk())
        title_box = next((n for n in nodes if n.has('game_title')),None)
        title_nodes = list(title_box.walk()) if title_box else nodes
        link = next((n for n in title_nodes if n.tag=='a' and project_url(n.attrs.get('href')) and n.text()),None)
        if link is None:
            link = next((n for n in nodes if n.tag=='a' and n.has('game_link') and project_url(n.attrs.get('href')) and n.text()),None)
        if link is None:
            # Ignore other creators in profile collections, but don't silently drop an own-project cell.
            if any(n.tag=='a' and project_url(n.attrs.get('href')) for n in nodes):
                raise ValueError('Own project cell has no recognizable title; refusing incomplete catalog.')
            continue
        url = project_url(link.attrs.get('href'))
        raw_id = cell.attrs.get('data-game_id') or ''
        stable = raw_id if raw_id.isdigit() else url
        if url in seen or stable in seen_ids:
            continue
        seen.add(url)
        seen_ids.add(stable)
        def field(name):
            return next((n.text() for n in nodes if n.has(name)), '')
        img = next((n for n in nodes if n.tag=='img' and any(artwork(n.attrs.get(k)) for k in ('data-lazy_src','data-src','src'))),None)
        cover = next((artwork(img.attrs.get(k)) for k in ('data-lazy_src','data-src','src') if artwork(img.attrs.get(k))),None) if img else None
        text = cell.text().lower()
        web = 'play in browser' in text or any(n.has('web_flag') or n.has('platform_web') or 'play in browser' in str(n.attrs.get('title','')).lower() for n in nodes)
        genre = field('game_genre') or 'INDIE GAME'
        key = stable.encode()
        color,dark,light = PALETTES[int(hashlib.sha256(key).hexdigest(),16)%len(PALETTES)]
        games.append(dict(id='itch-'+(raw_id if raw_id.isdigit() else url.rsplit('/',1)[-1]),title=link.text(),art=cover or 'assets/logo.svg',color=color,dark=dark,light=light,genre=genre.upper(),description=field('game_text') or 'Discover this game on itch.io.',url=url,web=web,embed=''))
    if not games:
        raise ValueError('No studio projects found; retaining the existing catalog. Check for profile layout changes or a blocked request.')
    return games

def script(games):
    return '// Generated itch.io catalog. Do not edit; customize games.js instead.\nwindow.ITCH_GAMES = '+json.dumps(games,ensure_ascii=True,indent=2)+';\n'

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--html',type=Path,help='Optional saved public profile HTML for offline tests')
    p.add_argument('--output',type=Path,default=OUTPUT)
    args=p.parse_args()
    try:
        if args.html:
            html=args.html.read_text(encoding='utf-8')
        else:
            req=Request(PROFILE,headers={'User-Agent':'ExplodingPieStudiosArcade/2.0 (public catalog sync)','Accept':'text/html'})
            with urlopen(req,timeout=30) as response:
                if urlsplit(response.url).netloc != urlsplit(PROFILE).netloc:
                    raise ValueError('Unexpected redirect from studio profile')
                html=response.read(10_000_001)
                if len(html)>10_000_000:
                    raise ValueError('Profile exceeded expected size')
                html=html.decode('utf-8',errors='replace')
        games=parse_profile(html)
        data=script(games)
        if not args.output.exists() or args.output.read_text(encoding='utf-8')!=data:
            tmp=args.output.with_suffix('.tmp')
            tmp.write_text(data,encoding='utf-8')
            tmp.replace(args.output)
        print(f'Synced {len(games)} public projects: '+', '.join(g['title'] for g in games))
    except (OSError,ValueError) as e:
        print(f'Catalog sync failed; existing output left untouched: {e}',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
