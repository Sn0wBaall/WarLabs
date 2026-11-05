#!/bin/bash

service ssh start

# Cron queda activo desde el arranque del contenedor para el laboratorio de
# persistencia (tareas en /etc/cron.d y crontab de root).
service cron start

apachectl -D FOREGROUND
