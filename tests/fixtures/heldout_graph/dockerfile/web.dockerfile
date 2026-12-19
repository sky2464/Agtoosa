# Held-out fixture: not used for tuning parsers.
# FROM ghost AS phantom
FROM node:20 AS build
RUN echo "FROM fake AS inner"
FROM nginx:1.27 AS serve
COPY --from=build /app /usr/share/nginx/html
