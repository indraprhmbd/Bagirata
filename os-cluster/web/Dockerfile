FROM docker.io/library/alpine:3.20

RUN apk add --no-cache stress-ng busybox-extras \
    && mkdir -p /www

COPY entry.sh /usr/local/bin/entry.sh
RUN chmod +x /usr/local/bin/entry.sh

EXPOSE 80

CMD ["/usr/local/bin/entry.sh"]
