FROM golang:1.21-alpine AS builder

WORKDIR /app

RUN echo "https://mirror.yandex.ru/mirrors/alpine/v3.20/main" > /etc/apk/repositories \
    && echo "https://mirror.yandex.ru/mirrors/alpine/v3.20/community" >> /etc/apk/repositories \
    && apk update

RUN apk add --no-cache gcc musl-dev ffmpeg-dev pkgconfig

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN go build -o ingestion-video .

FROM alpine:latest

RUN apk add --no-cache ffmpeg ca-certificates

WORKDIR /app

COPY --from=builder /app/ingestion-video .

EXPOSE 8080

CMD ["./ingestion-video"]



