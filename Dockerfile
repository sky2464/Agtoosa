# DEV-323: Agtoosa container image. Non-root; mount the workspace at /workspace.
#   docker run --rm -v "$PWD:/workspace:ro" -v "$PWD/.agtoosa:/workspace/.agtoosa" agtoosa graph build
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE* ./
COPY agtoosa ./agtoosa
RUN pip install --no-cache-dir --upgrade pip build \
 && python -m build --wheel --outdir /dist .

FROM python:3.12-slim
LABEL org.opencontainers.image.title="agtoosa" \
      org.opencontainers.image.source="https://github.com/sky2464/Agtoosa" \
      org.opencontainers.image.licenses="MIT"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl && rm -f /tmp/*.whl \
 && groupadd --system --gid 10001 agtoosa \
 && useradd --system --uid 10001 --gid agtoosa --home-dir /home/agtoosa --create-home agtoosa \
 && mkdir -p /workspace && chown agtoosa:agtoosa /workspace
USER 10001:10001
WORKDIR /workspace
ENTRYPOINT ["agtoosa"]
CMD ["--help"]
