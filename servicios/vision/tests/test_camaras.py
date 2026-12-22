from vision_app.captura.camaras import Modo, interpretar_modos

# Salida real de «v4l2-ctl --list-formats-ext», abreviada.
SALIDA = """ioctl: VIDIOC_ENUM_FMT
\tType: Video Capture

\t[0]: 'MJPG' (Motion-JPEG, compressed)
\t\tSize: Discrete 640x480
\t\t\tInterval: Discrete 0.067s (15.000 fps)
\t\t\tInterval: Discrete 0.033s (30.000 fps)
\t\tSize: Discrete 1280x720
\t\t\tInterval: Discrete 0.033s (30.000 fps)
\t[1]: 'YUYV' (YUYV 4:2:2)
\t\tSize: Discrete 1920x1080
\t\t\tInterval: Discrete 0.200s (5.000 fps)
"""


def test_solo_modos_mjpg_de_mayor_a_menor():
    assert interpretar_modos(SALIDA) == (Modo(1280, 720, 30), Modo(640, 480, 30))


def test_un_dispositivo_de_metadatos_no_es_una_camara():
    assert interpretar_modos("ioctl: VIDIOC_ENUM_FMT\n\tType: Video Capture\n") == ()
