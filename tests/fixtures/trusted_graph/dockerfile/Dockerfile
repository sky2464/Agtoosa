# FROM commented AS ghost
FROM python:3.12 AS builder
RUN pip install build
FROM python:3.12-slim AS runtime
COPY --from=builder /app /app
