#!/usr/bin/env python3
"""Genera una página compartible por cada video propio del portafolio: v/<id>/index.html + og.jpg.

El link preview de WhatsApp, Instagram o Telegram no ejecuta JavaScript: lee las etiquetas og: del
HTML tal cual. Por eso cada video tiene su página estática, con título, imagen y video propios.
El id sale de la ruta (portfolio/<empresa>/video/<nombre>.mp4 -> <empresa>-<nombre>); la misma regla
vive en enlaceDeVideo() de assets/js/modules/video-provider.js: si una cambia, cambia la otra.

Diseño de la página (se abre sobre todo en teléfono): primera pantalla con el video centrado, título
y WhatsApp; segunda con tiras de más videos (de la misma empresa y del mismo tipo) y los botones a la
sección y a la web completa.

Uso (desde la raíz del sitio):  python3 scripts/compartir.py
Idempotente: reescribe v/ entero y la parte de /v/ del sitemap. Correrlo tras cada video nuevo
(videos-web lo hace al publicar).
"""
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
SITIO = 'https://displayz.studio'
VIDEO_BASE = 'https://displayz-videos.displayz.workers.dev/'
RUTA = re.compile(r'portfolio/([^/]+)/video/([^/]+)\.mp4')
W, H = 1200, 630
# Mismo criterio que CONFIG.EVENTOS del sitio: estas etiquetas, si el video es horizontal, viven en Eventos.
EVENTOS = {'Boda', '15 años', 'Cumpleaños', 'Certamen', 'Evento', 'Feria'}
MAS = {  # etiqueta del video -> «Ver más …»
    'Reel para redes': 'reels', 'Boda': 'bodas', '15 años': 'videos de 15 años', 'Cumpleaños': 'cumpleaños',
    'Certamen': 'certámenes', 'Evento': 'eventos', 'Feria': 'ferias', 'Institucional': 'videos institucionales',
    'Spot publicitario': 'spots', 'Bienes raíces': 'bienes raíces', 'Video musical': 'videos musicales',
}


def slug(t: str) -> str:  # igual que slugify() de portfolio.js
    t = unicodedata.normalize('NFD', t)
    t = re.sub(r'[̀-ͯ]', '', t).lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


def og_imagen(origen: Path, destino: Path) -> None:
    """1200x630: miniatura centrada sobre su propio fondo desenfocado y oscurecido, con un play."""
    mini = Image.open(origen).convert('RGB')
    ancho, alto = mini.size
    fondo = mini.resize((W, round(W * alto / ancho)), Image.LANCZOS)
    arriba = (fondo.height - H) // 2
    fondo = fondo.crop((0, arriba, W, arriba + H)).filter(ImageFilter.GaussianBlur(40))
    fondo = Image.blend(fondo, Image.new('RGB', (W, H), (8, 4, 12)), 0.55)
    escala = min((H - 60) / alto, (W - 120) / ancho)
    m = mini.resize((round(ancho * escala), round(alto * escala)), Image.LANCZOS)
    x, y = (W - m.width) // 2, (H - m.height) // 2
    mascara = Image.new('L', m.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, *m.size), 28, fill=255)
    fondo.paste(m, (x, y), mascara)
    capa = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    cx, cy, r = W // 2, H // 2, 62
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(0, 0, 0, 150), outline=(255, 255, 255, 235), width=4)
    d.polygon([(cx - 18, cy - 28), (cx - 18, cy + 28), (cx + 30, cy)], fill=(255, 255, 255, 245))
    fondo = Image.alpha_composite(fondo.convert('RGBA'), capa).convert('RGB')
    logo = Image.open(RAIZ / 'assets/images/logotipo.png').convert('RGBA')
    logo = logo.resize((190, round(190 * logo.height / logo.width)), Image.LANCZOS)
    fondo.paste(logo, (36, H - logo.height - 30), logo)
    fondo.save(destino, 'JPEG', quality=82, optimize=True)


PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-Q38R0X46XS"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('consent', 'default', {{ ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'denied' }});
  gtag('js', new Date());
  gtag('config', 'G-Q38R0X46XS');
</script>
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{titulo_pagina}</title>
<meta name="description" content="{descripcion}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow">
<meta property="og:type" content="video.other">
<meta property="og:site_name" content="Displayz.Studio">
<meta property="og:title" content="{titulo_pagina}">
<meta property="og:description" content="{descripcion}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{url}og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:video" content="{video}">
<meta property="og:video:secure_url" content="{video}">
<meta property="og:video:type" content="video/mp4">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{titulo_pagina}">
<meta name="twitter:description" content="{descripcion}">
<meta name="twitter:image" content="{url}og.jpg">
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/images/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet">
<style>
:root {{ --violet:#8D00A6; --blue:#0172DC; --teal:#017352; --red:#5C0000; --line:#241a30; --muted:#b9b3c2;
  --grad:linear-gradient(90deg,var(--red) 0%,var(--violet) 12%,var(--blue) 65%,var(--teal) 100%); }}
* {{ box-sizing:border-box; margin:0; }}
html {{ background:#0a0510; color:#fff; font-family:'Inter',sans-serif; scroll-behavior:smooth; -webkit-text-size-adjust:100%; }}
body {{ background:radial-gradient(90% 700px at 10% 0, rgba(141,0,166,.8), transparent 70%),
  radial-gradient(80% 600px at 100% 12%, rgba(1,114,220,.6), transparent 70%),
  radial-gradient(90% 600px at 0 62%, rgba(1,115,82,.5), transparent 70%),
  radial-gradient(80% 500px at 100% 100%, rgba(141,0,166,.55), transparent 70%),
  radial-gradient(60% 400px at 100% 0, rgba(140,10,10,.55), transparent 70%), #0a0510; }}
a {{ color:inherit; }}
.pantalla {{ min-height:100svh; display:flex; flex-direction:column; align-items:center; padding:calc(30px + env(safe-area-inset-top)) 16px calc(14px + env(safe-area-inset-bottom)); }}
header {{ width:100%; display:flex; justify-content:center; padding-bottom:10px; }}
header img {{ height:26px; display:block; }}
.centro {{ flex:1; width:100%; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:20px; }}
.caja {{ position:relative; --a:{a}; width:min(100%, {ancho_max}, max(200px, calc((100svh - 370px) * var(--a)))); aspect-ratio:var(--a);
  border-radius:22px; overflow:hidden; background:#000; border:1px solid rgba(255,255,255,.18); box-shadow:0 18px 60px rgba(0,0,0,.45); }}
.caja video::-webkit-media-controls-mute-button, .caja video::-webkit-media-controls-volume-slider, .caja video::-webkit-media-controls-fullscreen-button {{ display:none; }}
.caja video {{ width:100%; height:100%; object-fit:contain; display:block; background:#000; }}
.controles {{ display:flex; gap:16px; justify-content:center; }}
.ctl {{ width:54px; height:54px; display:grid; place-items:center; border-radius:50%; border:1px solid rgba(255,255,255,.35);
  background:rgba(255,255,255,.14); color:#fff; cursor:pointer; backdrop-filter:blur(6px); }}
.ctl svg {{ width:26px; height:26px; fill:currentColor; }}
.ctl.on {{ background:#fff; color:#000; border-color:#fff; }}
.ctl:active {{ filter:brightness(1.15); transform:scale(.96); }}
.info {{ width:100%; max-width:420px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:4px; }}
h1 {{ font:700 clamp(22px,6vw,30px)/1.1 'Space Grotesk',sans-serif; text-wrap:balance; }}
.info p {{ color:var(--muted); font-size:15px; }}
.btn {{ display:flex; align-items:center; justify-content:center; gap:10px; width:100%; padding:15px 24px; border-radius:999px; border:1px solid transparent;
  font:700 16px 'Space Grotesk',sans-serif; text-decoration:none; text-align:center; }}
.btn svg {{ width:22px; height:22px; fill:currentColor; }}
.wa {{ margin-top:14px; background:#25D366; color:#04210f; }}
.pri {{ background:var(--grad) border-box; border:0; color:#fff; }}
.sec {{ border-color:#3a2d49; color:#fff; background:rgba(255,255,255,.04); }}
.btn:active {{ filter:brightness(1.12); }}
.bajar {{ margin-top:10px; padding:8px 14px; color:var(--muted); font-size:13px; text-decoration:none; display:flex; flex-direction:column; align-items:center; gap:2px; }}
.bajar span {{ display:block; animation:rebote 1.8s ease-in-out infinite; font-size:16px; }}
@keyframes rebote {{ 0%,100% {{ transform:translateY(0); }} 50% {{ transform:translateY(5px); }} }}
@media (prefers-reduced-motion:reduce) {{ .bajar span {{ animation:none; }} html {{ scroll-behavior:auto; }} }}
.mas {{ padding:36px 0 calc(40px + env(safe-area-inset-bottom)); display:flex; flex-direction:column; gap:30px; align-items:center; }}
.bloque {{ width:100%; max-width:720px; }}
h2 {{ font:700 22px/1.15 'Space Grotesk',sans-serif; padding:0 16px 14px; }}
.tira {{ display:flex; gap:12px; overflow-x:auto; scroll-snap-type:x mandatory; scroll-padding-inline:16px; padding:2px 16px 8px; scrollbar-width:none; -webkit-overflow-scrolling:touch; }}
.tira::-webkit-scrollbar {{ display:none; }}
.card {{ position:relative; flex:0 0 auto; height:230px; aspect-ratio:var(--a); scroll-snap-align:start; border-radius:16px; overflow:hidden; border:1px solid var(--line); text-decoration:none; background:#0d0712; }}
.card.h {{ height:auto; width:min(76vw,290px); }}
.card img {{ width:100%; height:100%; object-fit:cover; display:block; }}
.card::after {{ content:''; position:absolute; inset:45% 0 0; background:linear-gradient(transparent, rgba(0,0,0,.85)); }}
.card b {{ position:absolute; z-index:1; left:10px; right:10px; bottom:9px; font:600 13px/1.2 'Space Grotesk',sans-serif; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }}
.card i {{ position:absolute; z-index:1; top:10px; right:10px; width:28px; height:28px; border-radius:50%; background:rgba(0,0,0,.55); display:grid; place-items:center; }}
.card i::before {{ content:''; border-left:9px solid #fff; border-top:6px solid transparent; border-bottom:6px solid transparent; margin-left:2px; }}
.acciones {{ width:100%; max-width:420px; padding:0 16px; display:flex; flex-direction:column; gap:12px; }}
@media (min-width:700px) {{ .caja {{ width:min(100%, {ancho_max}, max(240px, calc((100svh - 370px) * var(--a)))); }} }}
</style>
</head>
<body>
<section class="pantalla">
  <header><a href="/" aria-label="Displayz.Studio"><img src="/assets/images/logotipo.svg" alt="Displayz.Studio"></a></header>
  <div class="centro">
    <div class="caja">
      <video id="v" src="{video}" poster="{poster}" playsinline muted autoplay loop controls preload="auto"></video>
    </div>
    <div class="controles">
      <button class="ctl" id="audio" type="button" aria-label="Activar audio" title="Audio"></button>
      <button class="ctl" id="pantalla" type="button" aria-label="Pantalla completa" title="Pantalla completa"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h6v2H6v4H4zm10 0h6v6h-2V6h-4zM4 14h2v4h4v2H4zm14 4h-4v2h6v-6h-2z"/></svg></button>
    </div>
    <main class="info">
      <h1>{titulo}</h1>
      {linea_empresa}
      <a class="btn wa" href="{wa}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.39 1.26 4.81L2 22l5.4-1.36a9.94 9.94 0 0 0 4.64 1.15h.01c5.46 0 9.9-4.45 9.9-9.91 0-2.65-1.03-5.13-2.9-7C17.17 3.03 14.7 2 12.04 2Zm0 18.11h-.01a8.2 8.2 0 0 1-4.18-1.15l-.3-.18-3.11.78.83-3.03-.2-.31a8.18 8.18 0 0 1-1.27-4.39c0-4.53 3.7-8.22 8.24-8.22 2.2 0 4.27.86 5.83 2.42a8.16 8.16 0 0 1 2.41 5.82c0 4.53-3.7 8.26-8.24 8.26Zm4.51-6.16c-.25-.12-1.46-.72-1.68-.8-.23-.08-.39-.12-.56.12-.16.25-.64.8-.78.96-.14.16-.29.18-.53.06-.25-.12-1.05-.39-2-1.23-.74-.66-1.24-1.48-1.38-1.72-.15-.25-.02-.38.11-.5.11-.11.25-.29.37-.43.12-.15.16-.25.24-.41.08-.16.04-.31-.02-.43-.06-.12-.56-1.36-.77-1.86-.2-.49-.41-.42-.56-.43h-.48c-.16 0-.43.06-.66.31-.22.25-.86.85-.86 2.07 0 1.22.89 2.39 1.01 2.56.12.16 1.75 2.68 4.25 3.75.59.26 1.06.41 1.42.52.6.19 1.14.16 1.57.1.48-.07 1.46-.6 1.66-1.17.21-.58.21-1.08.15-1.18-.06-.1-.23-.16-.48-.28Z"/></svg>Escríbenos por WhatsApp</a>
    </main>
  </div>
  <a class="bajar" href="#mas">Más trabajos<span aria-hidden="true">↓</span></a>
</section>
<section class="mas" id="mas">
{bloques}
  <div class="acciones">
    <a class="btn pri" href="{url_seccion}">Ver más {etiqueta_mas}</a>
    <a class="btn sec" href="/">Conocer la web completa</a>
  </div>
</section>
<script>
(function () {{
  var v = document.getElementById('v'), a = document.getElementById('audio'), p = document.getElementById('pantalla');
  var MUDO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4zm12.6 3 2.2-2.2-1.1-1.1-2.2 2.2-2.2-2.2-1.1 1.1 2.2 2.2-2.2 2.2 1.1 1.1 2.2-2.2 2.2 2.2 1.1-1.1z"/></svg>';
  var SUENA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4zM14 3.2v2.1a7 7 0 0 1 0 13.4v2.1a9 9 0 0 0 0-17.6z"/></svg>';
  // El navegador solo deja arrancar solo un video mudo; el toque del botón es el que activa el audio.
  function pintar() {{ a.innerHTML = v.muted ? MUDO : SUENA; a.classList.toggle('on', !v.muted); a.setAttribute('aria-label', v.muted ? 'Activar audio' : 'Silenciar'); }}
  a.addEventListener('click', function () {{ v.muted = !v.muted; if (!v.muted) {{ v.volume = 1; v.play(); }} }});
  v.addEventListener('volumechange', pintar);
  p.addEventListener('click', function () {{
    v.muted = false; v.volume = 1; v.play().catch(function () {{}}); // pantalla completa = a ver con sonido
    if (v.requestFullscreen) v.requestFullscreen().catch(function () {{}});
    else if (v.webkitEnterFullscreen) v.webkitEnterFullscreen(); // iPhone
  }});
  pintar();
}})();
</script>
</body>
</html>
"""


def tarjeta(p: dict) -> str:
    e = html.escape
    return (f'<a class="card{" h" if p["horizontal"] else ""}" style="--a:{p["a"]}" href="/v/{p["id"]}/"><img src="/{p["mini"]}" alt="" loading="lazy" decoding="async">'
            f'<i></i><b>{e(p["titulo"])}</b></a>')


def bloque(titulo: str, piezas: list) -> str:
    if not piezas:
        return ''
    return (f'  <div class="bloque"><h2>{html.escape(titulo)}</h2><div class="tira">'
            + ''.join(tarjeta(p) for p in piezas) + '</div></div>')


def main() -> int:
    empresas = json.loads((RAIZ / 'database/empresas.json').read_text())
    piezas = []
    for c in empresas:
        for v in c.get('videos', []):
            if v.get('provider') != 'archivo':
                continue
            m = RUTA.fullmatch(v['url'])
            if not m:
                print('ruta sin patrón, se omite:', v['url'], file=sys.stderr)
                continue
            mini = v.get('miniatura_vertical') or v['miniatura']
            ancho, alto = Image.open(RAIZ / mini).size
            piezas.append({
                'id': f'{m[1]}-{m[2]}', 'v': v, 'empresa_slug': c['slug'], 'nombre': c['nombre'],
                'publica': c.get('publico') is not False, 'mini': mini, 'titulo': v['titulo'],
                'evento': v.get('evento') or '', 'ancho': ancho, 'alto': alto,
                'a': f'{ancho} / {alto}', 'horizontal': ancho > alto,
            })

    destino = RAIZ / 'v'
    if destino.exists():
        shutil.rmtree(destino)
    e = html.escape
    for p in piezas:
        carpeta = destino / p['id']
        carpeta.mkdir(parents=True)
        og_imagen(RAIZ / p['mini'], carpeta / 'og.jpg')
        empresa = p['nombre'] if p['publica'] else ''
        titulo_pagina = f'{p["titulo"]} — {empresa}' if empresa else p['titulo']
        descripcion = f'{titulo_pagina}. Producción audiovisual, fotografía y diseño — Displayz.Studio'
        ev = p['evento']
        s = slug(ev)
        url_seccion = f'/eventos.html?tipo={s}' if p['horizontal'] and ev in EVENTOS else f'/video.html?cat={s}'
        if not ev:
            url_seccion = '/video.html'
        propias = [q for q in piezas if q['empresa_slug'] == p['empresa_slug'] and q is not p] if p['publica'] else []
        parecidas = [q for q in piezas if q['evento'] == ev and q['empresa_slug'] != p['empresa_slug']] if ev else []
        etiqueta = MAS.get(ev, 'trabajos')
        bloques = '\n'.join(b for b in (
            bloque(f'Más de {p["nombre"]}', propias[:8]),
            bloque(f'Más {etiqueta}', parecidas[:8]),
        ) if b)
        wa = 'https://wa.me/50764498833?text=' + quote(f'Hola, vi el video «{p["titulo"]}» y quiero hablar sobre mi marca')
        (carpeta / 'index.html').write_text(PLANTILLA.format(
            titulo_pagina=e(titulo_pagina), descripcion=e(descripcion), url=f'{SITIO}/v/{p["id"]}/',
            video=VIDEO_BASE + p['v']['url'], poster='/' + p['mini'], titulo=e(p['titulo']),
            linea_empresa=f'<p>{e(empresa)}</p>' if empresa else '', a=p['a'],
            ancho_max='720px' if p['horizontal'] else '420px', bloques=bloques,
            url_seccion=url_seccion, etiqueta_mas=e(etiqueta), wa=wa,
        ))

    # Sitemap: las páginas de siempre más una por video; se reescribe solo la parte /v/.
    mapa = RAIZ / 'sitemap.xml'
    lineas = [l for l in mapa.read_text().splitlines() if '/v/' not in l and '</urlset>' not in l]
    lineas += [f'  <url><loc>{SITIO}/v/{p["id"]}/</loc></url>' for p in piezas] + ['</urlset>']
    mapa.write_text('\n'.join(lineas) + '\n')
    print(f'{len(piezas)} páginas en v/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
