#!/bin/bash
# curl -fsSL https://pkg.cloudflare.com/cloudflare-public-v2.gpg | tee /usr/share/keyrings/cloudflare-public-v2.gpg >/dev/null
apt-get update 
## 安装最新版本的 cloudflared 带密钥
## 仅更新
apt-get install --only-upgrade cloudflared
systemctl restart cloudflared.service