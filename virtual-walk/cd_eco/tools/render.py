"""SVG pages -> PDF through Chromium (Playwright) with Sarabun embedded; PNG previews through pdftoppm."""
import os, subprocess, base64
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, 'fonts')

def _font_css():
    css = ''
    for f, w in (('Sarabun-Regular.ttf', 400), ('Sarabun-Bold.ttf', 700)):
        b = base64.b64encode(open(os.path.join(FONTS, f), 'rb').read()).decode()
        css += f"@font-face{{font-family:'Sarabun';font-weight:{w};src:url(data:font/ttf;base64,{b}) format('truetype');}}\n"
    return css

def html_doc(svgs):
    pages = ''.join(f'<div class="pg">{s}</div>' for s in svgs)
    return ('<!doctype html><html><head><meta charset="utf-8"><style>' + _font_css() +
            '@page{size:420mm 297mm;margin:0}html,body{margin:0;padding:0}'
            '.pg{width:420mm;height:297mm;page-break-after:always;overflow:hidden}.pg:last-child{page-break-after:auto}'
            'svg{display:block}text{font-family:Sarabun;white-space:pre}</style></head><body>' + pages + '</body></html>')

def to_pdf(jobs):
    """jobs = [(svg list, pdf path, tmp html path)] -> one browser session (Node Playwright)."""
    import json, tempfile
    pairs = []
    for svgs, pdf, tmp in jobs:
        open(tmp, 'w').write(html_doc(svgs)); pairs.append([os.path.abspath(tmp), os.path.abspath(pdf)])
    jf = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(pairs, jf); jf.close()
    env = dict(os.environ); env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    subprocess.run(['node', os.path.join(HERE, 'pdfprint.js'), jf.name], check=True, env=env)

def previews(pdf, outdir, dpi=110):
    os.makedirs(outdir, exist_ok=True)
    subprocess.run(['pdftoppm', '-png', '-r', str(dpi), pdf, os.path.join(outdir, 'p')], check=True)
