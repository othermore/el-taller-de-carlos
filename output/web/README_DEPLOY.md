# Despliegue del Planificador Web 1:1 — «EL TALLER DE CARLOS»

Esta carpeta `output/web/` es una aplicación **100% estática** (HTML5 + CSS + JavaScript puro, sin servidor ni dependencias externas) lista para publicar en **`https://taller.kidux.org`** o abrir directamente en local con doble clic sobre `index.html`.

## Opción 1 — Publicar en GitHub Pages (`taller.kidux.org`)

1. Sube el contenido de `output/web/` a la rama `gh-pages` (o carpeta `/docs`) de tu repositorio de GitHub.
   - Ya incluye el archivo **`CNAME`** con `taller.kidux.org` y el archivo vacío **`.nojekyll`**.
2. En tu proveedor DNS para `kidux.org`, crea un registro **`CNAME`**:
   - **Host / Nombre:** `taller`
   - **Destino / Valor:** `<tu-usuario>.github.io`
3. En GitHub → *Settings → Pages*, activa **Enforce HTTPS** cuando el certificado de `taller.kidux.org` quede validado.

## Opción 2 — Publicar en Servidor Propio (Nginx / Caddy / Cloudflare Pages / Netlify)

Copia íntegramente el contenido de `output/web/` a la raíz web de `taller.kidux.org` (por ejemplo `/var/www/taller.kidux.org/`). Todas las rutas son relativas (`./...`), por lo que también funciona en cualquier subcarpeta.

Ejemplo mínimo en **Caddy**:
```caddy
taller.kidux.org {
    root * /var/www/taller.kidux.org
    file_server
}
```

## Cómo añadir futuras siluetas para Carlos (sincronización automática)

Actualmente el catálogo incluye **16 piezas de vinilo** (iniciales y bajo demanda), todos los soportes del kit y los 12 imanes `zalati`.
Cuando diseñes una herramienta nueva para Carlos:
1. Añade su entrada en `config.json` (puedes marcar `"is_new": true` para mostrar la insignia **`¡NUEVA!`**) y su generador en `src/tool_silhouettes.py`.
2. Ejecuta:
   ```bash
   /opt/homebrew/bin/python3 src/build_all.py --all
   ```
3. Vuelve a subir `output/web/` a `taller.kidux.org`: la nueva herramienta aparecerá automáticamente en el catálogo interactivo a escala 1:1 sin editar una sola línea de HTML ni JS.
