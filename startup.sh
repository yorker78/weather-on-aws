#!/bin/bash
set -eux

COMPOSE_VERSION=v5.8.1
BUILDX_VERSION=v0.39.1

until dnf install -y docker git; do sleep 5; done
until [ -b /dev/sdf ]; do sleep 5; done

blkid /dev/sdf || mkfs.xfs -L weather-data /dev/sdf

mkdir -p /data
echo 'LABEL=weather-data /data xfs defaults,nofail,x-systemd.before=docker.service 0 2' >> /etc/fstab
systemctl daemon-reload
mount /data

# Amazon Linux has no Compose, and its Buildx is too old for it
plugins=/usr/local/lib/docker/cli-plugins
mkdir -p $plugins
curl -fsSL --retry 5 -o $plugins/docker-compose https://github.com/docker/compose/releases/download/$COMPOSE_VERSION/docker-compose-linux-aarch64
curl -fsSL --retry 5 -o $plugins/docker-buildx https://github.com/docker/buildx/releases/download/$BUILDX_VERSION/buildx-$BUILDX_VERSION.linux-arm64
chmod +x $plugins/*
systemctl enable --now docker

# Kept on the data disk: a new server must reuse the old database password
if [ ! -f /data/weather.env ]; then
  (umask 077; {
    echo DB_USER=weather
    echo "DB_PASS=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"
    echo PGDATA_DIR=/data/postgres
  } > /data/weather.env) 2>/dev/null
fi

git clone https://github.com/yorker78/weather-on-aws.git /opt/weather
cp /opt/weather/deploy/weather-loader.* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now weather-loader.timer
systemctl start --no-block weather-loader.service
