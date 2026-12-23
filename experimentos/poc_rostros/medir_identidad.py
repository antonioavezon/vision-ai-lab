"""¿Desde qué tamaño de rostro distingue SFace a las personas? Y con qué límite.

Usa LFW (http://vis-www.cs.umass.edu/lfw/), que no está en el repositorio. Cada foto se
reduce hasta que el rostro mide lo indicado, se le añade el ruido y la compresión de una
cámara, y se vuelve a detectar, alinear y extraer. Las referencias se toman a tamaño natural.

Uso, desde servicios/vision, en dos pasos. El primero se puede repartir en partes:
    PYTHONPATH=. .venv/bin/python ../../experimentos/poc_rostros/medir_identidad.py extraer LFW SALIDA 0 4
    PYTHONPATH=. .venv/bin/python ../../experimentos/poc_rostros/medir_identidad.py analizar SALIDA
"""

import pickle
import sys
from pathlib import Path

import cv2
import numpy as np

from vision_app.experimental.calidad import LimitesCalidad, medir
from vision_app.experimental.sface import SFace
from vision_app.experimental.yunet import YuNet

MODELOS = Path("../../modelos/experimental")
ANCHOS = (20, 30, 40, 50, 65, 80, 100)
CON_VARIAS, FOTOS, AJENOS = 100, 14, 1500


def elegir(lfw: Path) -> list[tuple[str, Path]]:
    personas = sorted(p for p in lfw.iterdir() if p.is_dir())
    fotos = {p.name: sorted(p.glob("*.jpg")) for p in personas}
    varias = [n for n, f in fotos.items() if len(f) >= 10][:CON_VARIAS]
    solas = [n for n, f in fotos.items() if len(f) == 1][:AJENOS]
    return [(n, f) for n in varias for f in fotos[n][:FOTOS]] + [(n, fotos[n][0]) for n in solas]


def extraer(lfw: Path, salida: Path, parte: int, partes: int) -> None:
    cv2.setNumThreads(2)
    red, sface = (
        YuNet(MODELOS / "face_detection_yunet_2026may.onnx", 0.5),
        SFace(MODELOS / "face_recognition_sface_2021dec.onnx"),
    )
    azar = np.random.default_rng(parte)
    sin_limites = LimitesCalidad()
    filas = []

    def leer(imagen):
        """El rostro más céntrico: LFW recorta alrededor de la persona que da nombre a la foto."""
        h, w = imagen.shape[:2]
        hallados = red.detectar(imagen)
        if not hallados:
            return None
        d = min(hallados, key=lambda d: np.hypot(d.centro[0] - w / 2, d.centro[1] - h / 2))
        alineado = sface.alinear(imagen, d)
        return d, sface.extraer(alineado), medir(imagen, alineado, d, sin_limites)

    for nombre, ruta in elegir(lfw)[parte::partes]:
        original = cv2.imread(str(ruta))
        natural = leer(original)
        if natural is None:
            filas.append((nombre, ruta.name, 0, None, None, None))
            continue
        filas.append((nombre, ruta.name, 0, natural[1], natural[2], natural[0].ancho))
        for ancho in ANCHOS:
            f = ancho / natural[0].ancho
            if f >= 1:
                continue
            chica = cv2.resize(original, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            ruidosa = np.clip(chica + azar.normal(0, 4, chica.shape), 0, 255).astype(np.uint8)
            jpeg = cv2.imencode(".jpg", ruidosa, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
            visto = leer(cv2.imdecode(jpeg, cv2.IMREAD_COLOR))
            datos = (None, None, None) if visto is None else (visto[1], visto[2], visto[0].ancho)
            filas.append((nombre, ruta.name, ancho, *datos))
    (salida / f"identidad_{parte}.pkl").write_bytes(pickle.dumps(filas))


def analizar(salida: Path) -> None:
    filas = [f for a in salida.glob("identidad_*.pkl") for f in pickle.loads(a.read_bytes())]
    porfoto = {(n, f, w): (e, c) for n, f, w, e, c, _ in filas}
    natural = {(n, f): e for (n, f, w), (e, _) in porfoto.items() if w == 0 and e is not None}
    cuenta: dict[str, list[str]] = {}
    for n, f in natural:
        cuenta.setdefault(n, []).append(f)
    varias = [n for n, f in cuenta.items() if len(f) >= 9]
    ajenos = [n for n, f in cuenta.items() if len(f) == 1]
    # Referencias: 6 fotos por persona; las demás se reservan para probar.
    galeria = {n: np.stack([natural[n, f] for f in sorted(cuenta[n])[:6]]) for n in varias}
    print(f"{len(varias)} personas registradas y {len(ajenos)} ajenas")
    print("Una sola imagen; similitud = media de las 3 referencias más parecidas")
    limites = (0.30, 0.363, 0.40, 0.45, 0.50)
    print(
        "ancho  detectada  propia[p5 p50]  ajena[p50 p99 p99.9 max]  "
        + "  ".join(f"≥{u}" for u in limites)
    )
    for ancho in (0, *ANCHOS):
        propias, impropias, vistas, total = [], [], 0, 0
        for n in varias:
            for f in sorted(cuenta[n])[6:]:
                e, _ = porfoto.get((n, f, ancho), (None, None))
                total += 1
                if e is None:
                    continue
                vistas += 1
                s = {m: np.sort(g @ e)[-3:].mean() for m, g in galeria.items()}
                propias.append(s[n])
                impropias += [v for m, v in s.items() if m != n]
        for n in ajenos:
            e, _ = porfoto.get((n, cuenta[n][0], ancho), (None, None))
            if e is not None:
                impropias += [np.sort(g @ e)[-3:].mean() for g in galeria.values()]
        if not propias:
            continue
        p, i = np.array(propias), np.array(impropias)
        celdas = "  ".join(
            f"{100 * (p >= u).mean():.0f}%/{100 * (i >= u).mean():.3f}%" for u in limites
        )
        print(
            f"{ancho or 'natural':>7} {100 * vistas / total:5.0f}%  {np.percentile(p, [5, 50]).round(2)}"
            f"  {np.percentile(i, [50, 99, 99.9]).round(2)} {i.max():.2f}  {celdas}"
        )
    print("(aciertos de la propia persona / coincidencias falsas por cada comparación)")
    for ancho in (0, *ANCHOS):
        c = [v[1] for (n, f, w), v in porfoto.items() if w == ancho and v[1] is not None]
        if c:
            print(
                ancho or "natural",
                "nitidez p10/p50",
                np.percentile([q.nitidez for q in c], [10, 50]).round(0),
                "confianza p10",
                round(float(np.percentile([q.confianza for q in c], 10)), 2),
                "giro p90",
                round(float(np.percentile([q.giro for q in c], 90)), 2),
                "brillo p5",
                round(float(np.percentile([q.brillo for q in c], 5))),
                "contraste p5",
                round(float(np.percentile([q.contraste for q in c], 5))),
            )


if __name__ == "__main__":
    if sys.argv[1] == "extraer":
        extraer(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    else:
        analizar(Path(sys.argv[2]))
