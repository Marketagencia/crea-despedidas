#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genera redirects.conf (301) para las URLs antiguas de WordPress:

1. Cada artículo migrado a /blog/<slug>/ tenía su URL antigua en la raíz
   (https://creadespedidas.com/<slug>) -> redirige a /blog/<slug>/.
2. Las páginas de "servicio/producto" antiguas que siguen enlazadas desde
   dentro del contenido ya migrado de los artículos (detectadas escaneando
   blog/*/index.html) -> redirigen a la página nueva equivalente.

3. Artículos fusionados o renombrados (scripts/blog_redirects.json -> "blog"):
   /<viejo> y /blog/<viejo>/ -> /blog/<nuevo>/, sin cadenas.
4. URLs antiguas con tráfico que daban 404 (blog_redirects.json -> "legacy").

No requiere dependencias externas. Vuelve a ejecutarse cada vez que
sync_blog.py traiga artículos nuevos, para mantener redirects.conf al día.

Uso:
  python3 scripts/gen_redirects.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG_DIR = os.path.join(ROOT, "blog")
MANIFEST_PATH = os.path.join(BLOG_DIR, "_data.json")
OUT_PATH = os.path.join(ROOT, "redirects.conf")
EXTRA_PATH = os.path.join(ROOT, "scripts", "blog_redirects.json")

# Páginas de servicio/producto de la web antigua (WordPress) que siguen
# enlazadas desde el contenido de los artículos migrados. Se añaden a mano
# porque no viven en este repo; si aparecen enlaces nuevos, añádelos aquí.
SERVICE_MAP = {
    "pack-cena-espectaculo": "/restaurantes-despedidas-cumpleanos-valencia/",
    "pack-comida-charanga": "/restaurantes-despedidas-cumpleanos-valencia/",
    "restaurantes-despedidas": "/restaurantes-despedidas-cumpleanos-valencia/",
    "humor-amarillo-valencia": "/experiencias-actividades-valencia/",
    "karting-valencia-2": "/experiencias-actividades-valencia/",
    "paintball-valencia-despedidas-soltera-soltero": "/experiencias-actividades-valencia/",
    "fiesta-privada-velero": "/experiencias-actividades-valencia/",
    "banana-boat-valencia-3": "/experiencias-actividades-valencia/",
    "alquilar-motos-de-agua-valencia": "/experiencias-actividades-valencia/",
    "mega-big-paddle-valencia": "/experiencias-actividades-valencia/",
    "tiro-con-arco-valencia": "/experiencias-actividades-valencia/",
    "bubbles-valencia-despedidas": "/experiencias-actividades-valencia/",
}

LINK_RE = re.compile(r'href="https://creadespedidas\.com/([a-z0-9\-]+)/?"')


def load_blog_slugs():
    with open(MANIFEST_PATH, encoding="utf-8") as f:
        manifest = json.load(f)
    return sorted(set(e["slug"] for e in manifest))


def scan_referenced_slugs(blog_slugs_set):
    """Slugs no-blog enlazados desde dentro de los artículos ya migrados,
    para detectar páginas de servicio nuevas que aún no estén en SERVICE_MAP."""
    found = set()
    for slug in blog_slugs_set:
        path = os.path.join(BLOG_DIR, slug, "index.html")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        for m in LINK_RE.finditer(content):
            s = m.group(1)
            if s not in blog_slugs_set:
                found.add(s)
    return found


def main():
    blog_slugs = load_blog_slugs()
    blog_slugs_set = set(blog_slugs)

    referenced = scan_referenced_slugs(blog_slugs_set)
    unmapped = sorted(referenced - set(SERVICE_MAP))
    if unmapped:
        print("Aviso: slugs de servicio enlazados sin mapear en SERVICE_MAP (se omiten):")
        for s in unmapped:
            print(f"  - {s}")
        print("Añádelos a SERVICE_MAP en scripts/gen_redirects.py si quieres redirigirlos.\n")

    with open(EXTRA_PATH, encoding="utf-8") as f:
        extra = json.load(f)

    # origen -> destino. nginx no arranca si hay dos "location =" iguales,
    # por eso se acumula en un dict y gana la primera regla.
    rules = {}

    def add(origin, dest):
        rules.setdefault(origin, dest)

    for slug in blog_slugs:
        add(f"/{slug}", f"/blog/{slug}/")
        add(f"/{slug}/", f"/blog/{slug}/")
    for old, new in sorted(extra["blog"].items()):
        if old in blog_slugs_set:
            continue  # esa URL vuelve a ser un artículo real
        if new not in blog_slugs_set:
            raise SystemExit(f"blog_redirects.json: el destino '{new}' no existe")
        for origin in (f"/{old}", f"/{old}/", f"/blog/{old}", f"/blog/{old}/"):
            add(origin, f"/blog/{new}/")
    for slug, dest in sorted({**extra["legacy"], **SERVICE_MAP}.items()):
        add(f"/{slug}", dest)
        add(f"/{slug}/", dest)

    lines = [
        "# Generado por scripts/gen_redirects.py — NO editar a mano, se sobrescribe.",
        "# Redirecciones 301 a las URLs actuales de la web.",
        "",
    ]
    for origin, dest in rules.items():
        args = "" if "#" in dest else "$is_args$args"
        lines.append(f"location = {origin} {{ return 301 {dest}{args}; }}")

    lines.append("")
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Escrito {OUT_PATH}: {len(rules)} redirecciones.")


if __name__ == "__main__":
    main()
