# FROM commented AS block_ghost
FROM golang:1.22 AS compile
RUN go build ./...
FROM alpine:3.19 AS serve
COPY --from=compile /out /out
