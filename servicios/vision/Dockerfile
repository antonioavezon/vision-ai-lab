# Imagen del servicio «vision». Usa el mismo uv.lock y el mismo arranque que sin Docker.
FROM ghcr.io/astral-sh/uv:0.13.12 AS uv

FROM docker.io/library/python:3.13-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

# Bibliotecas que OpenCV y MediaPipe cargan al importarse, y v4l2-ctl para listar cámaras.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libegl1 libgles2 libglib2.0-0 libportaudio2 v4l-utils \
    && rm -rf /var/lib/apt/lists/*

# Primero solo las dependencias: esta capa se reutiliza mientras no cambien.
COPY pyproject.toml uv.lock .python-version ./
ENV UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
RUN uv sync --locked --no-dev --no-cache

COPY . .
# Sin privilegios de administrador dentro del contenedor.
USER 1000:1000
CMD ["./arrancar.sh"]
