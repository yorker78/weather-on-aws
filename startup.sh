#!/bin/bash
set -eux

until dnf install -y docker; do sleep 5; done
until [ -b /dev/sdf ]; do sleep 5; done

blkid /dev/sdf || mkfs.xfs -L weather-data /dev/sdf

mkdir -p /data
echo 'LABEL=weather-data /data xfs defaults,nofail,x-systemd.before=docker.service 0 2' >> /etc/fstab
systemctl daemon-reload
mount /data
systemctl enable --now docker
