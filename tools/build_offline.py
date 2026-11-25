"""Build one self-contained HTML of the prototype (all pictures and fonts inside), for networks that block github.io.
Usage: python3 tools/build_offline.py OUT.html   (run from the repo root; needs internet for the fonts)"""
import base64, re, sys, os, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1]
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()

def b64(path, mime):
    with open(path, 'rb') as f:
        return f'data:{mime};base64,' + base64.b64encode(f.read()).decode()

# every picture in the repo, by its path relative to the root
assets = {}
for d, _, files in os.walk(ROOT):
    if '.git' in d or 'tools' in d:
        continue
    for n in files:
        if n.endswith('.webp'):
            rel = os.path.relpath(os.path.join(d, n), ROOT).replace(os.sep, '/')
            assets[rel] = b64(os.path.join(d, n), 'image/webp')

# fixed paths in markup, CSS and JS strings (longest first so 's/toast_saved' wins over 'toast')
for rel in sorted(assets, key=len, reverse=True):
    html = re.sub(r'(?<=["\'`(])' + re.escape(rel) + r'(?=["\'`)])', assets[rel], html)

# paths built at run time (theme folder + name) go through a lookup table; patched after the fixed paths so the patch's own strings stay paths
js_map = 'const ASSETS=' + '{' + ','.join(f'"{k}":"{v}"' for k, v in assets.items() if k.startswith('t/')) + '};const A=p=>ASSETS[p]||p;\n'
html = html.replace("$('#' + id).src = th.dir + n + '.webp'", "$('#' + id).src = A(th.dir + n + '.webp')")
html = html.replace("new Image().src = th.dir + n + '.webp'", "new Image().src = A(th.dir + n + '.webp')")
html = html.replace("`url(${th.dir}tape.webp)`", "`url(${A(th.dir + 'tape.webp')})`")
html = html.replace("`url(${th.dir}back.webp)`", "`url(${A(th.dir + 'back.webp')})`")
html = html.replace("cardImg.src = th.dir + 'coupon.webp'", "cardImg.src = A(th.dir + 'coupon.webp')")

# the lookup table goes in front of the first script
i = html.index('<script')
j = html.index('>', i) + 1
html = html[:j] + '\n' + js_map + html[j:]

# fonts: Manrope and Inter, latin and cyrillic only, inlined
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'
m = re.search(r'<link rel="stylesheet" href="(https://fonts\.googleapis\.com/[^"]+)">', html)
if m:
    css = urllib.request.urlopen(urllib.request.Request(m.group(1).replace('&amp;', '&'), headers={'User-Agent': UA})).read().decode()
    blocks = re.findall(r'/\* ([a-z-]+) \*/\s*(@font-face \{.*?\})', css, re.S)
    cache, out = {}, []
    for subset, block in blocks:
        if subset not in ('latin', 'cyrillic'):
            continue
        url = re.search(r'url\((https://[^)]+)\)', block).group(1)
        if url not in cache:
            cache[url] = 'data:font/woff2;base64,' + base64.b64encode(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA})).read()).decode()
        out.append(block.replace(url, cache[url]))
    html = html.replace(m.group(0), '<style>' + '\n'.join(out) + '</style>')

left = sorted(set(re.findall(r'["\'`(]([\w/.-]+\.webp)', html.replace(js_map, ''))))
open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, round(os.path.getsize(OUT) / 1e6, 2), 'MB; unresolved:', left)
