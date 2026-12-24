"""Draws the pictures of this profile from live data and writes the project list into README.md.

Content comes from the portfolio (its database), activity from the public contribution calendar.
Text is drawn as outlines, so no font has to load. Usage: python build.py dist
"""
import base64, html, json, math, re, sys, traceback, unicodedata, urllib.request
from pathlib import Path
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

import utils.transport
import utils.session
ROOT, OUT = Path(__file__).parent, Path(sys.argv[1] if len(sys.argv) > 1 else 'dist')
SITE, USER = 'https://rifatportfolio-beige.vercel.app', 'rifat3790'
INK, SILK, CREAM, GOLD = '#2a0716', '#f3e6ee', '#f7e9c2', '#d9ad62'


def get(url):
    if not url.startswith(('https://rifatportfolio-beige.vercel.app/', 'https://github.com/')):
        raise ValueError(f'Unexpected address: {url}')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'profile-readme'}), timeout=30) as r:
        return r.read()


# ---------- Text as outlines ----------

FONT = TTFont(ROOT / 'assets/anybody-medium.woff2')
CMAP, UPM, SETS = FONT.getBestCmap(), FONT['head'].unitsPerEm, {}
num = lambda v: f'{v:.1f}'.rstrip('0').rstrip('.').replace('-0', '0', 1) if abs(v) < 0.05 else f'{v:.1f}'.rstrip('0').rstrip('.')


class Outline(BasePen):
    """Writes the same commands for every letter width, so one width can turn into another."""
    def __init__(self, glyphs, k, x, y):
        super().__init__(glyphs)
        self.d, self.at = [], lambda p: f'{num(x + p[0] * k)} {num(y - p[1] * k)}'
    def _moveTo(self, p): self.d.append('M' + self.at(p))
    def _lineTo(self, p): self.d.append('L' + self.at(p))
    def _qCurveToOne(self, a, p): self.d.append(f'Q{self.at(a)} {self.at(p)}')
    def _curveToOne(self, a, b, p): self.d.append(f'C{self.at(a)} {self.at(b)} {self.at(p)}')
    def _closePath(self): self.d.append('Z')


def glyphs_at(w):
    w = round(w, 1)
    return SETS.setdefault(w, FONT.getGlyphSet(location={'wdth': w}))

def clean(s):
    """Letters the font does not have lose their accent, or are left out."""
    out = ''
    for c in unicodedata.normalize('NFC', str(s)):
        out += c if ord(c) in CMAP else ''.join(x for x in unicodedata.normalize('NFKD', c) if ord(x) in CMAP and not unicodedata.combining(x))
    return re.sub(r'\s+', ' ', out).strip()

def width(s, size, w): return sum(glyphs_at(w)[CMAP[ord(c)]].width for c in s) * size / UPM

def letters(s, size, widths, x, y):
    out = []
    for c, w in zip(s, widths):
        gs, name = glyphs_at(w), CMAP[ord(c)]
        pen = Outline(gs, size / UPM, x, y)
        gs[name].draw(pen)
        out.append(''.join(pen.d))
        x += gs[name].width * size / UPM
    return out

def text(s, size, w, x, y, anchor='l', limit=None):
    s = clean(s)
    while limit and width(s, size, w) > limit and w > 52: w -= 2
    while limit and width(s, size, w) > limit and len(s) > 2: s = s[:-2].rstrip() + '-'
    x -= {'l': 0, 'm': 0.5, 'r': 1}[anchor] * width(s, size, w)
    return ''.join(letters(s, size, [w] * len(s), x, y))

def stretched(s, size, target, bumps):
    """Letter widths that follow `bumps` and still fill the line exactly."""
    lo, hi = -90, 90
    clamp = lambda v: min(150, max(50, v))
    for _ in range(14):
        mid = (lo + hi) / 2
        total = sum(glyphs_at(clamp(100 + b + mid))[CMAP[ord(c)]].width for c, b in zip(s, bumps)) * size / UPM
        lo, hi = (mid, hi) if total < target else (lo, mid)
    return [clamp(100 + b + lo) for b in bumps]


# ---------- Shared drawing ----------

DEFS = '''<linearGradient id="foil" x1="0" y1="0" x2="1" y2=".3"><stop offset="0" stop-color="#a87632"/><stop offset=".28" stop-color="#f4dfa6"/><stop offset=".52" stop-color="#c8964a"/><stop offset=".74" stop-color="#f7e9c2"/><stop offset="1" stop-color="#b4833b"/></linearGradient>
<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8d6128"/><stop offset=".35" stop-color="#f7e9c2"/><stop offset="1" stop-color="#8d6128"/></linearGradient>
<linearGradient id="glint"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".85"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="wine" cx=".75" cy="-.1" r="1"><stop offset="0" stop-color="#7a2347"/><stop offset="1" stop-color="#7a2347" stop-opacity="0"/></radialGradient>
<radialGradient id="wine2" cx="0" cy="1.1" r=".8"><stop offset="0" stop-color="#5a1534"/><stop offset="1" stop-color="#5a1534" stop-opacity="0"/></radialGradient>'''
SWING = '.s{animation:swing 5s ease-in-out infinite alternate}@keyframes swing{from{transform:rotate(-3.4deg)}to{transform:rotate(3.4deg)}}.g{animation:glint 7s ease-in-out infinite}@keyframes glint{0%,20%{transform:translateX(-300px)}80%,100%{transform:translateX(1300px)}}'

def save(name, w, h, label, css, body, defs=''):
    label = html.escape(label, quote=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}"><title>{label}</title><style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><defs>{DEFS}{defs}</defs>{body}</svg>', encoding='utf-8', newline='\n')

def card(w, h, body):
    r = f'<rect width="{w}" height="{h}" rx="26" '
    return f'<clipPath id="card"><rect width="{w}" height="{h}" rx="26"/></clipPath>{r}fill="{INK}"/>{r}fill="url(#wine)"/>{r}fill="url(#wine2)"/><g clip-path="url(#card)">{body}</g>'

def rail(y): return f'<rect y="{y - 6}" width="1200" height="12" fill="url(#bar)"/><rect class="g" y="{y - 6}" width="240" height="12" fill="url(#glint)"/>'

def tag(x, top, w, h, fill, ring, c=28):
    """A price tag with a real hole, hanging from its top centre."""
    return f'<path fill-rule="evenodd" d="M{x - w / 2:g} {top + c}L{x - w / 2 + c:g} {top}H{x + w / 2 - c:g}L{x + w / 2:g} {top + c}V{top + h:g}H{x - w / 2:g}ZM{x - 8} {top + 25}a8 8 0 1 0 16 0a8 8 0 1 0 -16 0" fill="{fill}"/><circle cx="{x}" cy="{top + 25}" r="10" fill="none" stroke="{ring}" stroke-width="4"/>'

def string(x, y, to): return f'<path d="M{x} {y + 6}V{to}" stroke="{GOLD}" stroke-width="3"/><circle cx="{x}" cy="{y}" r="13" fill="none" stroke="{GOLD}" stroke-width="4"/>'

def picture(url): return 'data:image/webp;base64,' + base64.b64encode(get(url)).decode()


# ---------- Pictures ----------

def cover(d):
    W, H, X, col, y0 = 1200, 600, 56, 690, 60
    names = [n.upper() for n in clean(d['name']).replace('Md. ', '').split(' ')][:2]
    size, frames = 190, 12

    def line(word, base, phase, fill):
        # A wave of width runs through the name while the line keeps its length.
        steps = []
        for f in range(frames):
            bumps = [34 * math.cos(2 * math.pi * (f / frames - i / len(word)) + phase) for i in range(len(word))]
            steps.append(letters(word, size, stretched(word, size, col, bumps), X, base))
        steps.append(steps[0])
        return f'<g fill="{fill}">' + ''.join(f'<path d="{steps[0][i]}"><animate attributeName="d" dur="11s" repeatCount="indefinite" values="{";".join(s[i] for s in steps)}"/></path>' for i in range(len(word))) + '</g>'

    roles = d['roles'][:4] or ['Full Stack Developer']
    n, each = len(roles), 3
    p = 100 / n
    css = SWING + f'.r{{opacity:0;animation:role {n * each}s infinite both}}@keyframes role{{0%{{opacity:0;transform:translateY(16px)}}{p * .16:.1f}%,{p * .84:.1f}%{{opacity:1;transform:none}}{p:.1f}%,100%{{opacity:0;transform:translateY(-16px)}}}}.dot{{animation:dot 1.8s ease-in-out infinite alternate}}@keyframes dot{{to{{opacity:.35}}}}'
    lines = ''.join(f'<path class="r" style="animation-delay:{i * each}s" fill="{CREAM}" d="{text(r, 44, 100, X, 512, limit=col)}"/>' for i, r in enumerate(roles)) if n > 1 else f'<path fill="{CREAM}" d="{text(roles[0], 44, 100, X, 512)}"/>'
    ph = d['photo']
    pw = 252 if ph['height'] > ph['width'] * 1.15 else 296
    phh = round(pw * ph['height'] / ph['width'])
    x, top, th = 975, y0 + 46, 46 + phh + 66
    person = f'''<g class="s" style="transform-origin:{x}px {y0}px">{string(x, y0, top + 24)}{tag(x, top, pw + 36, th, '#fffdfe', GOLD)}
<image x="{x - pw / 2:g}" y="{top + 48}" width="{pw}" height="{phh}" href="{picture(ph['url'])}"/><circle class="dot" cx="{x - pw / 2 + 9:g}" cy="{top + 48 + phh + 31}" r="7" fill="#1f8a5b"/><path fill="{INK}" d="{text(d['available'] or d['location'], 21, 88, x - pw / 2 + 26, top + 48 + phh + 38, limit=pw - 26)}"/></g>'''
    body = f'{line(names[0], 262, 0, SILK)}{line(names[1], 420, 2.2, "url(#name)")}{lines}{rail(y0)}{person}'
    save('cover.svg', W, H, f'{d["name"]}, {", ".join(roles)}, {d["location"]}', css, card(W, H, body),
         f'<linearGradient id="name" gradientUnits="userSpaceOnUse" x1="{X}" y1="0" x2="{X + col}" y2="120"><stop offset="0" stop-color="#c8964a"/><stop offset=".3" stop-color="#f4dfa6"/><stop offset=".55" stop-color="#d9ad62"/><stop offset=".78" stop-color="#f7e9c2"/><stop offset="1" stop-color="#c8964a"/><animateTransform attributeName="gradientTransform" type="translate" values="-180;180;-180" dur="7s" repeatCount="indefinite"/></linearGradient>')


def work(d):
    W, H, y0, gap, w = 1200, 520, 56, 392, 344
    items = [p for p in d['projects'] if p['image']]
    total = gap * len(items)
    css = SWING + f'.belt{{animation:belt {len(items) * 5}s linear infinite}}@keyframes belt{{to{{transform:translateX({-total}px)}}}}'
    defs = one = ''
    for i, p in enumerate(items):
        x, top, iw = gap * i + gap // 2, y0 + 52, w - 32
        ih = round(iw * 2 / 3)
        defs += f'<image id="p{i}" x="{x - iw / 2:g}" y="{top + 48}" width="{iw}" height="{ih}" preserveAspectRatio="xMidYMid slice" href="{picture(p["image"]["url"])}"/>'
        b = top + 48 + ih
        one += f'''<g class="s" style="transform-origin:{x}px {y0}px;animation-duration:{4.4 + i % 3 * .7:.1f}s;animation-delay:{-i * 1.3:.1f}s">{string(x, y0, top + 24)}{tag(x, top, w, 48 + ih + 104, '#fffdfe', GOLD, 34)}<use href="#p{i}"/>
<path fill="{INK}" d="{text(p['title'], 29, 88, x - iw / 2, b + 40, limit=iw)}"/><path d="M{x - iw / 2:g} {b + 56}H{x + iw / 2:g}" stroke="{INK}" stroke-opacity=".35" stroke-width="2" stroke-dasharray="6 5"/>
<path fill="#6d4658" d="{text(p['category'], 18, 88, x - iw / 2, b + 84, limit=150)}{text(', '.join(p['tech'][:2]), 18, 88, x + iw / 2, b + 84, 'r', limit=155)}"/></g>'''
    # The belt is drawn twice, so the loop has no seam.
    body = f'<rect y="{y0 - 6}" width="{W}" height="12" fill="url(#bar)"/><g class="belt"><g id="row">{one}</g><use href="#row" x="{total}"/></g><rect class="g" y="{y0 - 6}" width="240" height="12" fill="url(#glint)"/>'
    save('work.svg', W, H, 'Projects: ' + ', '.join(p['title'] for p in items), css, card(W, H, body), defs)


def services(d):
    W, H, cx, cy, R, each = 1200, 430, 600, 640, 560, 2.6
    names, n = d['services'], len(d['services'])
    p = 100 / n
    css = f'.n{{opacity:0;animation:show {n * each}s infinite both}}@keyframes show{{0%{{opacity:0;transform:translateY(26px)}}{p * .18:.2f}%,{p * .82:.2f}%{{opacity:1;transform:none}}{p:.2f}%,100%{{opacity:0;transform:translateY(-26px)}}}}.t{{transform-origin:{cx}px {cy}px;animation:turn {n * each}s infinite}}@keyframes turn{{' + ''.join(f'{i * p:.2f}%{{transform:rotate({-i * 360 / n:g}deg);animation-timing-function:cubic-bezier(.7,0,.2,1)}}{i * p + p * .3:.2f}%{{transform:rotate({-(i + 1) * 360 / n:g}deg)}}' for i in range(n)) + '100%{transform:rotate(-360deg)}}'
    def tick(i):
        a, long = i * math.pi / 48, i % 12 == 0
        r1, r2 = R - 18, R - (46 if long else 32)
        return f'<path d="M{cx + r1 * math.sin(a):.1f} {cy - r1 * math.cos(a):.1f}L{cx + r2 * math.sin(a):.1f} {cy - r2 * math.cos(a):.1f}" stroke-width="{5 if long else 2.5}"/>'
    face = f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#1c040e"/><circle cx="{cx}" cy="{cy}" r="{R}" fill="url(#wine)" opacity=".7"/><circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="url(#foil)" stroke-width="13"/>'
    words = ''.join(f'<g class="n" style="animation-delay:{i * each:g}s"><path fill="{CREAM}" d="{text(s, 62, 96, cx, 284, "m", limit=630)}"/><path fill="{GOLD}" d="{text(f"{i + 1} / {n}", 30, 100, cx, 346, "m")}"/></g>' for i, s in enumerate(names))
    save('services.svg', W, H, 'Services: ' + ', '.join(names), css, card(W, H, f'{face}<g class="t" stroke="#e6c583" stroke-linecap="round">{"".join(tick(i) for i in range(96))}</g><path d="M{cx} {cy - R + 4}v64" stroke="#fff6dc" stroke-width="7" stroke-linecap="round"/>{words}'))


def activity(_):
    page = get(f'https://github.com/users/{USER}/contributions').decode()
    days = {i: day for day, i in re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="(contribution-day-component-[\d-]+)"', page)}
    counts = {days[i]: 0 if n == 'No' else int(n.replace(',', '')) for i, n in re.findall(r'<tool-tip[^>]*? for="(contribution-day-component-[\d-]+)"[^>]*>\s*([\d,]+|No) contribution', page) if i in days}
    if len(counts) < 300: raise ValueError('The contribution calendar could not be read.')
    dates = sorted(counts)
    weeks = [dates[i:i + 7] for i in range(0, len(dates), 7)]
    sums = [sum(counts[x] for x in w) for w in weeks]
    total, top, active = sum(sums), max(1, *sums), sum(1 for v in counts.values() if v)
    W, H, base, tall, X = 1200, 400, 338, 158, 56
    step = (W - 2 * X) / len(weeks)
    css = '.b{transform-box:fill-box;transform-origin:50% 100%;animation:grow 1.2s cubic-bezier(.16,1,.3,1) both}@keyframes grow{from{transform:scaleY(.04)}}.w{animation:wave 9s linear infinite}@keyframes wave{from{transform:translateX(-300px)}to{transform:translateX(1300px)}}'
    months, bars, clip = '', '', ''
    last = ''
    for i, (w, s) in enumerate(zip(weeks, sums)):
        # Square root, so quiet weeks stay visible next to very busy ones.
        h = max(5, math.sqrt(s / top) * tall)
        bars += f'<rect class="b" style="animation-delay:{i * .025:.2f}s" x="{X + i * step + 2:.1f}" y="{base - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" rx="4" fill="{"url(#gold)" if s else "#5a2340"}"/>'
        clip += f'<rect x="{X + i * step + 2:.1f}" y="{base - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" rx="4"/>'
        name = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(w[0][5:7]) - 1]
        if name != last and 0 < i < len(weeks) - 2: months += text(name, 19, 90, X + i * step + 2, 370)
        last = name
    facts = [(f'{active}', 'active days'), (f'{max(sums)}', 'in the best week')]
    side = ''.join(f'<path fill="{CREAM}" d="{text(a, 46, 88, W - X - k * 200, 86, "r")}"/><path fill="#dcc5d2" d="{text(b, 21, 88, W - X - k * 200, 118, "r")}"/>' for k, (a, b) in enumerate(reversed(facts)))
    n = f'{total:,}'
    head = f'<path fill="url(#foil)" d="{text(n, 82, 88, X, 104)}"/><path fill="{SILK}" d="{text("contributions", 27, 92, X + width(n, 82, 88) + 20, 72)}{text("in the last year", 27, 92, X + width(n, 82, 88) + 20, 104)}"/>'
    save('activity.svg', W, H, f'{n} contributions on GitHub in the last year, {active} active days', css, card(W, H, f'{head}{side}{bars}<g clip-path="url(#bars)"><rect class="w" y="170" width="260" height="180" fill="url(#glint)" opacity=".75"/></g><path fill="#bfa3b1" d="{months}"/>'),
         f'<clipPath id="bars">{clip}</clipPath><linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4dfa6"/><stop offset="1" stop-color="#b4833b"/></linearGradient>')


def skills(d):
    W, H, size = 1200, 236, 30
    def row(names, y, seconds, back):
        x, out = 0, ''
        for i, s in enumerate(names):
            w = width(clean(s), size, 92) + 56
            gold = i % 3 == 1
            out += f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="66" rx="33" fill="{"url(#foil)" if gold else "#4d1029" if i % 3 == 0 else "#fffdfe"}"/><path fill="{CREAM if i % 3 == 0 else INK}" d="{text(s, size, 92, x + 28, y + 43)}"/>'
            x += w + 16
        copies = math.ceil(W / x) + 1
        name = f'm{y}'
        css = f'.{name}{{animation:{name} {seconds}s linear infinite{" reverse" if back else ""}}}@keyframes {name}{{to{{transform:translateX({-x:.0f}px)}}}}'
        return css, f'<g class="{name}"><g id="{name}">{out}</g>' + ''.join(f'<use href="#{name}" x="{x * k:.0f}"/>' for k in range(1, copies + 1)) + '</g>'
    a, b = row(d['skills'], 34, 46, False), row(d['skills'][::-1], 136, 54, True)
    save('skills.svg', W, H, 'Skills: ' + ', '.join(d['skills']), a[0] + b[0], card(W, H, a[1] + b[1]))


def buttons(_):
    css = '.sh{animation:s 3.6s ease-in-out infinite}@keyframes s{0%,35%{transform:translateX(-140px)}75%,100%{transform:translateX(420px)}}.a{animation:a 1.8s ease-in-out infinite alternate}@keyframes a{to{transform:translate(4px,-4px)}}'
    for name, label, gold in (('see-work', 'See my work', True), ('linkedin', 'LinkedIn', False), ('email', 'Email me', False)):
        w = round(width(label, 28, 90)) + 108
        fg, bg, dot = (INK, 'url(#foil)', INK) if gold else (CREAM, INK, GOLD)
        save(f'{name}.svg', w, 76, label, css, f'<clipPath id="card"><rect width="{w}" height="76" rx="38"/></clipPath><g clip-path="url(#card)"><rect width="{w}" height="76" fill="{bg}"/>{"" if gold else f'<rect x="1.5" y="1.5" width="{w - 3}" height="73" rx="36.5" fill="none" stroke="{GOLD}" stroke-width="3"/>'}<rect class="sh" width="110" height="76" fill="url(#glint)" opacity="{".7" if gold else ".16"}"/></g><path fill="{fg}" d="{text(label, 28, 90, 30, 47)}"/><circle cx="{w - 38}" cy="38" r="26" fill="{dot}"/><path class="a" d="M{w - 45} 45L{w - 32} 32M{w - 43} 32H{w - 32}V43" fill="none" stroke="{"#f4dfa6" if gold else INK}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>')


def readme(d):
    """The list between the two markers, because links inside a picture cannot be clicked."""
    md = lambda s: re.sub(r'([\\`*_\[\]<>|])', r'\\\1', re.sub(r'\s+', ' ', str(s)).strip())
    ok = lambda u: u if re.fullmatch(re.escape(SITE) + r'/[\w./-]+', u) else SITE
    rows = '\n'.join(f'| [**{md(p["title"])}**]({ok(p["url"])}) | {md(p["category"])} | {md(", ".join(p["tech"]))} |' for p in d['projects'][:6])
    block = f'<!-- projects -->\n| Project | Type | Made with |\n| :-- | :-- | :-- |\n{rows}\n\n[See all {int(d["projectCount"])} projects]({SITE}/projects)\n<!-- /projects -->'
    path = ROOT / 'README.md'
    old = path.read_text(encoding='utf-8')
    new = re.sub(r'<!-- projects -->.*?<!-- /projects -->', lambda _: block, old, flags=re.S)
    if new != old: path.write_text(new, encoding='utf-8', newline='\n')


def main():
    data = json.loads(get(f'{SITE}/profile.json'))
    failed = []
    for step in (cover, work, services, activity, skills, buttons, readme):
        # One source being down must not take the other pictures with it: the last good one stays.
        try:
            step(data)
            print('done  ', step.__name__)
        except Exception:
            failed.append(step.__name__)
            traceback.print_exc()
    sys.exit(f'Kept the old version of: {", ".join(failed)}' if failed else 0)


if __name__ == '__main__':
    main()
