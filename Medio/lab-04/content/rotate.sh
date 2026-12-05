#!/bin/sh
find /var/log/atlas -type f -mtime +7 -delete
