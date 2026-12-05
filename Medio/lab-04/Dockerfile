FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends apache2 libapache2-mod-php php-sqlite3 openssh-server cron && \
    rm -rf /var/lib/apt/lists/*

RUN useradd -m -s /bin/bash mara && \
    groupadd ops && usermod -aG ops mara && \
    echo 'mara:bruma2026!' | chpasswd && \
    mkdir -p /run/sshd /var/lib/atlas /opt/atlas/bin /var/log/atlas && \
    chown root:ops /opt/atlas/bin && chmod 750 /opt/atlas/bin

RUN rm /var/www/html/index.html
COPY html/ /var/www/html/
COPY content/seed.php /tmp/seed.php
RUN php /tmp/seed.php && rm /tmp/seed.php && \
    chown -R root:www-data /var/lib/atlas && chmod 750 /var/lib/atlas && \
    chmod 640 /var/lib/atlas/atlas.db && \
    chown -R root:root /var/www/html && chmod -R go-w /var/www/html

COPY content/rotate.sh /opt/atlas/bin/rotate.sh
RUN chown root:ops /opt/atlas/bin/rotate.sh && chmod 770 /opt/atlas/bin/rotate.sh
COPY content/atlas-cron /etc/cron.d/atlas
RUN chmod 644 /etc/cron.d/atlas

COPY content/flag.txt /root/flag.txt
RUN chmod 600 /root/flag.txt

COPY content/start.sh /start.sh
RUN chmod 755 /start.sh

EXPOSE 80 22
CMD ["/start.sh"]
