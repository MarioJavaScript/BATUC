FROM rust:1.100.1-slim-trixie AS compilar
WORKDIR /src
RUN rustup target add wasm32-unknown-unknown
COPY Cargo.toml Cargo.lock ./
COPY nucleo nucleo
COPY servidor servidor
RUN --mount=type=cache,target=/usr/local/cargo/registry --mount=type=cache,target=/src/target \
    cargo build --locked --release -p servidor \
    && cargo rustc --locked -p nucleo --profile wasm --target wasm32-unknown-unknown --crate-type cdylib \
    && mkdir /salida && cp target/release/servidor target/wasm32-unknown-unknown/wasm/nucleo.wasm /salida/

FROM python:3.15-slim-trixie
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ingesta ingesta
COPY avisos avisos
COPY web web
COPY --from=compilar /salida/nucleo.wasm web/
COPY --from=compilar /salida/servidor /usr/local/bin/
RUN useradd --system --uid 10001 batuc && mkdir /datos && chown batuc /datos
USER batuc
ENV BATUC_DATOS=/datos BATUC_HOST=0.0.0.0 PYTHONUNBUFFERED=1
VOLUME /datos
EXPOSE 8080
# 503 es "todavía sin datos": el servidor está vivo.
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import http.client as h; c = h.HTTPConnection('127.0.0.1', 8080, timeout=4); c.request('GET', '/api/estado'); raise SystemExit(c.getresponse().status not in (200, 503))"]
CMD ["servidor"]
