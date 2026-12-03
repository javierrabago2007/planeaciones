"""Publica el Generador de planeaciones en Firebase Hosting con la sesion de Cloud Shell
(API oficial de Google). Solo sube los archivos publicos de la pagina (los de la carpeta de arriba).
No activa pagos ni borra nada. Resultado: https://generador-planeaciones.web.app
(si ese nombre ya lo tiene otra persona en el mundo, prueba los siguientes de la lista)."""
import gzip, hashlib, json, os, subprocess, sys, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # carpeta de la pagina
CANDIDATOS = [os.environ["FB_SITIO"]] if os.environ.get("FB_SITIO") else [
    "generador-planeaciones", "planeaciones-nem", "planeaciones-sonora", "generador-planeaciones-nem"]
PROYECTO = os.environ.get("DEVSHELL_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT") or ""
API = os.environ.get("FB_API", "https://firebasehosting.googleapis.com/v1beta1")

# Que se sube: index.html y los .css/.js sueltos (por ahora todo esta en index.html).
CARPETAS = ()
SUELTOS = (".html", ".css", ".js", ".webmanifest")


def token():
    if os.environ.get("FB_PRUEBA"):
        return "prueba"
    r = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        print("ERROR: esta consola no tiene permiso para usar tu cuenta.")
        print("Cierra esta ventana, abre de nuevo el enlace y marca CONFIAR EN EL REPOSITORIO.")
        print(r.stderr.strip()[:300])
        sys.exit(1)
    return r.stdout.strip()


def pedir(metodo, url, datos=None, crudo=None):
    cab = {"Authorization": "Bearer " + TOKEN, "x-goog-user-project": PROYECTO}
    if crudo is not None:
        cuerpo = crudo
        cab["Content-Type"] = "application/octet-stream"
    else:
        cuerpo = json.dumps(datos).encode() if datos is not None else b""
        cab["Content-Type"] = "application/json"
    s = urllib.request.Request(url, data=cuerpo, method=metodo, headers=cab)
    with urllib.request.urlopen(s, timeout=90) as r:
        t = r.read()
        return json.loads(t) if t.strip() else {}


def archivos_de_la_pagina():
    archivos, contenido = {}, {}
    for raiz, carpetas, nombres in os.walk(AQUI):
        carpetas[:] = [c for c in carpetas if not c.startswith(".")]
        for n in nombres:
            ruta = os.path.join(raiz, n)
            rel = os.path.relpath(ruta, AQUI).replace(os.sep, "/")
            permitido = rel.startswith(CARPETAS) or ("/" not in rel and rel.endswith(SUELTOS))
            if n.startswith(".") or n.endswith(".txt") or not permitido:
                continue
            with open(ruta, "rb") as f:
                gz = gzip.compress(f.read(), 9, mtime=0)
            h = hashlib.sha256(gz).hexdigest()
            archivos["/" + rel] = h
            contenido[h] = gz
    return archivos, contenido


if not PROYECTO:
    sys.exit("ERROR: no se sabe el proyecto de Google. Abre la consola con el enlace de las instrucciones.")
TOKEN = token()
def es_mio(sitio):
    """True si el sitio ya existe dentro de este proyecto de Google."""
    try:
        pedir("GET", f"{API}/projects/{PROYECTO}/sites/{sitio}")
        return True
    except urllib.error.HTTPError:
        return False


def elegir_sitio():
    for c in CANDIDATOS:
        if es_mio(c):
            print(f"1/4 La direccion {c}.web.app ya era tuya")
            return c
        try:
            pedir("POST", f"{API}/projects/{PROYECTO}/sites?siteId={c}", {})
            print(f"1/4 Direccion reservada: {c}.web.app")
            return c
        except urllib.error.HTTPError as e:
            print(f"    {c}.web.app no disponible ({e.code}), pruebo otra...")
    sys.exit("ERROR: ninguna direccion de la lista esta libre. Manda captura de esta pantalla.")


print("Proyecto:", PROYECTO)
try:
    SITIO = elegir_sitio()
    archivos, contenido = archivos_de_la_pagina()
    if "/index.html" not in archivos:
        sys.exit("ERROR: no se encontro index.html")
    print("2/4 Archivos preparados:", len(archivos))
    # html, js, css y manifiesto: siempre se revisa si hay version nueva (la pagina sigue
    # funcionando sin datos gracias a sw.js, que guarda su propia copia).
    cfg = {"config": {"headers": [
        {"glob": "**/*.@(html|js|css|webmanifest)", "headers": {"Cache-Control": "no-cache"}}]}}
    ver = pedir("POST", f"{API}/sites/{SITIO}/versions", cfg)["name"]
    r = pedir("POST", f"{API}/{ver}:populateFiles", {"files": archivos})
    faltan = r.get("uploadRequiredHashes", [])
    for i, h in enumerate(faltan, 1):
        pedir("POST", r["uploadUrl"] + "/" + h, crudo=contenido[h])
        print(f"3/4 Subiendo {i} de {len(faltan)}", end="\r", flush=True)
    print()
    pedir("PATCH", f"{API}/{ver}?update_mask=status", {"status": "FINALIZED"})
    pedir("POST", f"{API}/sites/{SITIO}/releases?versionName={ver}", {})
    print("4/4 Publicado")
    print(f"\n=== LISTO === https://{SITIO}.web.app")
except urllib.error.HTTPError as e:
    print("\n=== ERROR", e.code, "=== manda captura de esta pantalla")
    print(e.read().decode(errors="replace")[:1200])
    sys.exit(1)
