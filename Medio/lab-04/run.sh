#!/usr/bin/env bash
set -euo pipefail

lab_name=$(basename "$PWD")
image_name="warlabs/atlas-lab"
ssh_port="2224"
web_port="8084"

docker build -t "${image_name}" .
docker run -d \
  --name "${lab_name}" \
  -p "${ssh_port}:22" \
  -p "${web_port}:80" \
  "${image_name}"
