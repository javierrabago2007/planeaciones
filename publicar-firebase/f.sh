#!/usr/bin/env bash
# Publica el Generador de planeaciones en Firebase Hosting desde Cloud Shell:  bash publicar-firebase/f.sh
AQUI="$(cd "$(dirname "$0")" && pwd)"
# Primero trae la versión más nueva de GitHub (Cloud Shell guarda la copia vieja).
echo "Descargando la versión más nueva del generador..."
git -C "$AQUI/.." pull --ff-only || echo "Aviso: no se pudo actualizar la copia; se publica la que hay."
python3 "$AQUI/f.py"
