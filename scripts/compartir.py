#!/usr/bin/env python3
"""Genera una página compartible por cada video propio del portafolio: v/<id>/index.html + og.jpg.

El link preview de WhatsApp, Instagram o Telegram no ejecuta JavaScript: lee las etiquetas og: del
HTML tal cual. Por eso cada video tiene su página estática, con título, imagen y video propios.
El id sale de la ruta (portfolio/<empresa>/video/<nombre>.mp4 -> <empresa>-<nombre>); la misma regla
vive en enlaceDeVideo() de assets/js/modules/video-provider.js: si una cambia, cambia la otra.

Uso (desde la raíz del sitio):  python3 scripts/compartir.py
Idempotente: reescribe v/ entero y la parte de /v/ del sitemap. Correrlo tras cada video nuevo
(videos-web lo hace en --aplicar).
"""
import html
import json
import re
import shutil
import sys
from urllib.parse import quote
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
SITIO = 'https://displayz.studio'
VIDEO_BASE = 'https://displayz-videos.displayz.workers.dev/'
RUTA = re.compile(r'portfolio/([^/]+)/video/([^/]+)\.mp4')
W, H = 1200, 630


def og_imagen(origen: Path, destino: Path) -> tuple[int, int]:
    """1200x630: miniatura centrada sobre su propio fondo desenfocado y oscurecido, con un play."""
    mini = Image.open(origen).convert('RGB')
    ancho, alto = mini.size
    fondo = mini.resize((W, round(W * alto / ancho)), Image.LANCZOS)
    arriba = (fondo.height - H) // 2
    fondo = fondo.crop((0, arriba, W, arriba + H)).filter(ImageFilter.GaussianBlur(40))
    fondo = Image.blend(fondo, Image.new('RGB', (W, H), (8, 4, 12)), 0.55)
    # La miniatura entra entera: vertical a la altura del lienzo, horizontal a casi todo el ancho.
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
    return mini.size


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
<meta name="viewport" content="width=device-width, initial-scale=1.0">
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
:root {{ --violet:#8D00A6; --blue:#0172DC; --teal:#017352; --red:#5C0000; --panel:#0d0712; --line:#241a30; --muted:#b9b3c2; }}
* {{ box-sizing:border-box; margin:0; }}
html {{ background:#000; color:#fff; font-family:'Inter',sans-serif; }}
body {{ min-height:100dvh; display:flex; flex-direction:column; align-items:center; gap:18px; padding:16px 16px 28px;
  background:radial-gradient(120% 60% at 50% 0, rgba(141,0,166,.28), transparent 70%), #000; }}
header {{ width:100%; max-width:720px; display:flex; justify-content:space-between; align-items:center; }}
header img {{ height:26px; display:block; }}
header a.mas {{ color:var(--muted); font-size:14px; text-decoration:none; }}
header a.mas:hover {{ color:#fff; }}
.caja {{ position:relative; width:100%; max-width:{ancho_max}; aspect-ratio:{aspecto}; max-height:calc(100dvh - 250px); min-height:220px;
  margin-inline:auto; border-radius:20px; overflow:hidden; background:#000; border:1px solid var(--line); }}
.caja video {{ width:100%; height:100%; object-fit:contain; display:block; background:#000; }}
.audio {{ position:absolute; left:12px; bottom:12px; display:none; align-items:center; gap:8px; padding:10px 16px; border:0; border-radius:999px;
  background:rgba(0,0,0,.65); color:#fff; font:600 14px 'Inter',sans-serif; cursor:pointer; backdrop-filter:blur(6px); }}
.audio.on {{ display:inline-flex; }}
.audio svg {{ width:18px; height:18px; fill:currentColor; }}
.info {{ width:100%; max-width:720px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:6px; }}
h1 {{ font:700 clamp(22px,5vw,34px)/1.1 'Space Grotesk',sans-serif; text-wrap:balance; }}
.info p {{ color:var(--muted); font-size:15px; }}
.wa {{ margin-top:10px; display:inline-flex; align-items:center; gap:10px; padding:14px 26px; border-radius:999px; background:#25D366; color:#04210f;
  font:700 16px 'Space Grotesk',sans-serif; text-decoration:none; }}
.wa svg {{ width:22px; height:22px; fill:currentColor; }}
.wa:hover {{ filter:brightness(1.08); }}
.mas2 {{ margin-top:6px; color:var(--muted); font-size:14px; text-decoration:underline; text-underline-offset:3px; }}
</style>
</head>
<body>
<header>
  <a href="/" aria-label="Displayz.Studio"><img src="/assets/images/logotipo.svg" alt="Displayz.Studio"></a>
  <a class="mas" href="/video.html">Ver más trabajos</a>
</header>
<div class="caja">
  <video id="v" src="{video}" poster="{poster}" playsinline muted autoplay loop controls preload="auto"></video>
  <button class="audio on" id="audio" type="button"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4zm12.6 3 2.2-2.2-1.1-1.1-2.2 2.2-2.2-2.2-1.1 1.1 2.2 2.2-2.2 2.2 1.1 1.1 2.2-2.2 2.2 2.2 1.1-1.1z"/></svg>Activar el audio</button>
</div>
<main class="info">
  <h1>{titulo}</h1>
  {linea_empresa}
  <a class="wa" href="{wa}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.39 1.26 4.81L2 22l5.4-1.36a9.94 9.94 0 0 0 4.64 1.15h.01c5.46 0 9.9-4.45 9.9-9.91 0-2.65-1.03-5.13-2.9-7C17.17 3.03 14.7 2 12.04 2Zm0 18.11h-.01a8.2 8.2 0 0 1-4.18-1.15l-.3-.18-3.11.78.83-3.03-.2-.31a8.18 8.18 0 0 1-1.27-4.39c0-4.53 3.7-8.22 8.24-8.22 2.2 0 4.27.86 5.83 2.42a8.16 8.16 0 0 1 2.41 5.82c0 4.53-3.7 8.26-8.24 8.26Zm4.51-6.16c-.25-.12-1.46-.72-1.68-.8-.23-.08-.39-.12-.56.12-.16.25-.64.8-.78.96-.14.16-.29.18-.53.06-.25-.12-1.05-.39-2-1.23-.74-.66-1.24-1.48-1.38-1.72-.15-.25-.02-.38.11-.5.11-.11.25-.29.37-.43.12-.15.16-.25.24-.41.08-.16.04-.31-.02-.43-.06-.12-.56-1.36-.77-1.86-.2-.49-.41-.42-.56-.43h-.48c-.16 0-.43.06-.66.31-.22.25-.86.85-.86 2.07 0 1.22.89 2.39 1.01 2.56.12.16 1.75 2.68 4.25 3.75.59.26 1.06.41 1.42.52.6.19 1.14.16 1.57.1.48-.07 1.46-.6 1.66-1.17.21-.58.21-1.08.15-1.18-.06-.1-.23-.16-.48-.28Z"/></svg>Escríbenos por WhatsApp</a>
  <a class="mas2" href="/">Conocer Displayz.Studio</a>
</main>
<script>
(function () {{
  var v = document.getElementById('v'), b = document.getElementById('audio');
  // El navegador solo deja arrancar solo un video mudo; el toque del botón es el que activa el audio.
  b.addEventListener('click', function () {{ v.muted = false; v.volume = 1; v.play(); b.classList.remove('on'); }});
  v.addEventListener('volumechange', function () {{ if (!v.muted) b.classList.remove('on'); }});
}})();
</script>
</body>
</html>
"""


def main() -> int:
    empresas = json.loads((RAIZ / 'database/empresas.json').read_text())
    destino = RAIZ / 'v'
    if destino.exists():
        shutil.rmtree(destino)
    ids = []
    for c in empresas:
        for v in c.get('videos', []):
            if v.get('provider') != 'archivo':
                continue
            m = RUTA.fullmatch(v['url'])
            if not m:
                print('ruta sin patrón, se omite:', v['url'], file=sys.stderr)
                continue
            id_ = f'{m[1]}-{m[2]}'
            carpeta = destino / id_
            carpeta.mkdir(parents=True)
            mini = RAIZ / (v.get('miniatura_vertical') or v['miniatura'])
            ancho, alto = og_imagen(mini, carpeta / 'og.jpg')
            titulo = v['titulo']
            empresa = '' if c.get('publico') is False else c['nombre']
            titulo_pagina = f'{titulo} — {empresa}' if empresa else titulo
            tail = 'Producción audiovisual, fotografía y diseño — Displayz.Studio'
            descripcion = f'{titulo_pagina}. {tail}'
            wa_texto = f'Hola, vi el video «{titulo}» y quiero hablar sobre mi marca'
            horizontal = ancho > alto
            e = html.escape
            (carpeta / 'index.html').write_text(PLANTILLA.format(
                titulo_pagina=e(titulo_pagina), descripcion=e(descripcion), url=f'{SITIO}/v/{id_}/',
                video=VIDEO_BASE + v['url'], poster='/' + (v.get('miniatura_vertical') or v['miniatura']),
                titulo=e(titulo), linea_empresa=f'<p>{e(empresa)}</p>' if empresa else '',
                aspecto=f'{ancho} / {alto}', ancho_max='720px' if horizontal else '420px',
                wa='https://wa.me/50764498833?text=' + quote(wa_texto),
            ))
            ids.append(id_)
    # Sitemap: las páginas de siempre más una por video; se reescribe solo la parte /v/.
    mapa = RAIZ / 'sitemap.xml'
    lineas = [l for l in mapa.read_text().splitlines() if '/v/' not in l and '</urlset>' not in l]
    lineas += [f'  <url><loc>{SITIO}/v/{i}/</loc></url>' for i in ids] + ['</urlset>']
    mapa.write_text('\n'.join(lineas) + '\n')
    print(f'{len(ids)} páginas en v/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
