#!/bin/sh
set -e
service ssh start
service cron start
exec apachectl -D FOREGROUND
