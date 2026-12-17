FROM golang:1.25-alpine AS build
COPY main.go /src/main.go
RUN CGO_ENABLED=0 go build -o /snapshot /src/main.go

FROM mysql:8.4
COPY --from=build /snapshot /usr/local/bin/snapshot
COPY seed.sql /seed.sql
RUN chown mysql:mysql /docker-entrypoint-initdb.d /var/lib/mysql
USER mysql
ENV PORT=10000
EXPOSE 10000
ENTRYPOINT ["/usr/local/bin/snapshot"]
