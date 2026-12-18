#!/usr/bin/env python3
"""Generate the public arcade catalog from Exploding Pie Studios' itch profile."""
import argparse
import hashlib
import json
import re
import sys
import time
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


def rgb(value, background='#ffffff'):
    """Parse a theme's solid CSS color; blend translucent colors over its background."""
    value = (value or '').strip().lower().removesuffix('!important').strip()
    value = {'white':'#ffffff', 'black':'#000000', 'transparent':'#00000000'}.get(value, value)
    if re.fullmatch(r'#[0-9a-f]{3,4}', value):
        value = '#' + ''.join(ch * 2 for ch in value[1:])
    alpha = 1.0
    if re.fullmatch(r'#[0-9a-f]{6}([0-9a-f]{2})?', value):
        channels = [int(value[i:i+2], 16) for i in (1,3,5)]
        if len(value)==9:
            alpha = int(value[7:9],16) / 255
    else:
        match = re.fullmatch(r'rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)(?:\s*,\s*(\d*\.?\d+)%?)?\s*\)',value)
        if not match:
            return None
        channels = [float(x) for x in match.groups()[:3]]
        if match.group(4) is not None:
            alpha = float(match.group(4))
            if '%' in value:
                alpha /= 100
    if not 0 <= alpha <= 1 or any(not 0<=c<=255 for c in channels):
        return None
    behind = [int(background[i:i+2],16) for i in (1,3,5)]
    return '#' + ''.join(f'{round(c*alpha+b*(1-alpha)):02x}' for c,b in zip(channels, behind))

def contrast(a,b):
    def luminance(color):
        x = [int(color[i:i+2],16)/255 for i in (1,3,5)]
        x = [v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in x]
        return sum(v*w for v,w in zip(x,(.2126,.7152,.0722)))
    hi,lo=sorted((luminance(a),luminance(b)),reverse=True)
    return (hi+.05)/(lo+.05)

def readable(fg,bg):
    if fg and contrast(fg,bg)>=4.5:
        return fg
    return max(('#000000','#ffffff'),key=lambda c:contrast(c,bg))

def extract_theme(html):
    tree=Tree()
    tree.feed(html)
    # Read only CSS, not descriptions or script text.
    nodes=list(tree.root.walk())
    css='\n'.join(n.text() for n in nodes if n.tag=='style')
    css=re.sub(r'/\*.*?\*/','',css,flags=re.S)
    variables={}
    for key,value in re.findall(r'(--itchio_[a-z0-9_]+)\s*:\s*([^;{}]+)',css,re.I):
        variables[key.lower()]=value.strip()
    # The theme editor also puts colors in wrapper/inner_column CSS rules.
    # Use these as fallback when an older page omits custom properties.
    rules={}
    for selectors,body in re.findall(r'([^{}]+)\{([^{}]*)\}',css):
        for selector in selectors.split(','):
            name=selector.strip()
            if name in ('#wrapper','.wrapper','#inner_column','.inner_column','.inner_column a','.inner_column .button','#inner_column .button'):
                props=rules.setdefault(name,{})
                props.update((k.strip().lower(),v.strip()) for k,v in re.findall(r'([\w-]+)\s*:\s*([^;{}]+)',body))
    wrapper={**rules.get('.wrapper',{}),**rules.get('#wrapper',{})}
    inner={**rules.get('.inner_column',{}),**rules.get('#inner_column',{})}
    button={**rules.get('.inner_column .button',{}),**rules.get('#inner_column .button',{})}
    for n in nodes:
        if n.attrs.get('id') in ('wrapper','inner_column'):
            props = dict((k.strip().lower(),v.strip()) for k,v in re.findall(r'([\w-]+)\s*:\s*([^;{}]+)',n.attrs.get('style') or ''))
            target=wrapper if n.attrs.get('id')=='wrapper' else inner
            target.update(props)
            variables.update({k:v for k,v in props.items() if k.startswith('--itchio_')})
    bg=rgb(variables.get('--itchio_bg_color') or wrapper.get('background-color') or wrapper.get('background'))
    panel=rgb(variables.get('--itchio_bg2_color') or inner.get('background-color') or inner.get('background'),bg or '#ffffff') or bg
    accent=rgb(variables.get('--itchio_button_color') or variables.get('--itchio_link_color') or button.get('background-color') or button.get('background') or rules.get('.inner_column a',{}).get('color'),panel or '#ffffff')
    text_color=rgb(variables.get('--itchio_text_color') or inner.get('color') or wrapper.get('color'),panel or '#ffffff')
    marquee=rgb(variables.get('--itchio_button_fg_color') or button.get('color'),accent or '#ffffff')
    if not panel or not accent:
        return None
    return dict(color=accent,dark=panel,light=readable(text_color,panel),marquee=readable(marquee or text_color,accent))


def official_embed(src, accent='#333333'):
    """Recognize a public HTML upload, then use itch's supported external player.
    Never use the raw CDN URL as a player, or an arbitrary iframe from a description.
    """
    try:
        url=urlsplit(urljoin('https://itch.io/',src or ''))
        if url.scheme!='https':
            return ''
        if url.netloc=='itch.io':
            match=re.fullmatch(r'/embed-upload/([1-9][0-9]*)/?',url.path)
        elif url.netloc in ('html-classic.itch.zone','html.itch.zone','v6p9d9t4.ssl.hwcdn.net'):
            match=re.match(r'^/html/([1-9][0-9]*)/',url.path)
        else:
            return ''
        if match:
            color=accent.removeprefix('#') if re.fullmatch(r'#[0-9a-fA-F]{6}',accent) else '333333'
            return f'https://itch.io/embed-upload/{match.group(1)}?color={color}'
    except ValueError:
        pass
    return ''

def read_playable_embed(html, accent='#333333'):
    tree=Tree()
    tree.feed(html)
    for widget in tree.root.walk():
        if not widget.has('html_embed_widget'):
            continue
        for frame in widget.walk():
            if not frame.has('game_frame'):
                continue
            def dimension(key,fallback):
                try:
                    value=int(frame.attrs.get(key, ''))
                    return value if 1<=value<=10000 else fallback
                except (TypeError,ValueError):
                    return fallback
            width=dimension('data-width',960)
            height=dimension('data-height',540)
            for node in frame.walk():
                if node.tag=='iframe':
                    embed=official_embed(node.attrs.get('src'),accent)
                    if embed:
                        return dict(web=True,embed=embed,embedWidth=width,embedHeight=height)
                pending=node.attrs.get('data-iframe')
                if pending:
                    embedded=Tree()
                    embedded.feed(pending)
                    for n in embedded.root.walk():
                        if n.tag=='iframe':
                            embed=official_embed(n.attrs.get('src'),accent)
                            if embed:
                                return dict(web=True,embed=embed,embedWidth=width,embedHeight=height)
    return None


def enrich_themes(games):
    """Fetch public game themes server-side; keep the generic catalog on individual failures."""
    for game in games:
        url=project_url(game['url'])
        if not url:
            continue
        try:
            req=Request(url,headers={'User-Agent':'ExplodingPieStudiosArcade/2.1 (public theme sync)','Accept':'text/html'})
            with urlopen(req, timeout=15) as response:
                if project_url(response.url)!=url:
                    raise ValueError('Unexpected project redirect')
                data=response.read(10_000_001)
                if len(data)>10_000_000:
                    raise ValueError('Project page exceeded expected size')
            html=data.decode('utf-8',errors='replace')
            palette=extract_theme(html)
            if palette:
                game.update(palette)
                print(f"Theme: {game['title']} — {palette['color']} / {palette['dark']} / {palette['light']}")
            else:
                print('Theme not recognized: '+game['title']+' (using generic colors)')
            player=read_playable_embed(html,game['color'])
            if player:
                game.update(player)
                print(f"Playable embed: {game['title']} ({player['embedWidth']}x{player['embedHeight']})")
            elif game['web']:
                print('Web game: '+game['title']+' (embed not detected; itch.io link retained)')
            else:
                print('Download: '+game['title'])
        except (OSError,ValueError) as e:
            print(f"Theme unavailable: {game['title']} ({e}); using generic colors",file=sys.stderr)
        finally:
            time.sleep(.5)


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
        if not args.html:
            enrich_themes(games)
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
