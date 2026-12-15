# 拾光树莓派版

在 64 位 Raspberry Pi OS 或 Debian 上使用 Docker Compose v2.20.2 以上版本、Node.js 22.13+、npm、OpenSSL、iproute2 和 Bash。使用有 Docker 权限的普通账户安装。准备足够空间给 Chromium、Python 和媒体库，优先选择 SSD。

## 新设备

在仓库根目录运行以下命令。默认安装到空目录 ~/shiguang。脚本在当前源码目录运行 npm ci，已有设备请勿覆盖。

```bash
bash deploy/pi/install.sh
```

默认构建本机架构镜像、编译网页、生成设备独立密码和一年期自签名证书、启用 MemU 插件、等待健康检查，并用临时库生成中文测试 PDF。可通过 PI_HOME、PI_BIND、PI_PORT 选择目录、监听地址和端口。默认 8766 端口只应在受信任的家庭网络使用，请勿在路由器上转发。

访问 https://设备主机名.local:8766/ 或证书中列出的设备地址。用户名为 shiguang，密码保存在安装目录 keys/admin。通过设备本地核对 keys/tls.crt 指纹。保管好 keys 和 state，禁止提交到 Git。模型配置位于 state/models.json，格式见 couple/routes.py。没有配置模型或绑定微信时，健康检查通过仅代表基础服务就绪。

## 可选配网

仅在 NetworkManager 管理 wlan0 且支持 AP 模式的机器使用。需要 python3-dbus、dnsmasq-base 和 systemd。以下步骤仅适用于尚未配置该服务的新设备。请在仓库根目录操作。

```bash
sudo install -d -m 700 /etc/shiguang
sudo install -m 600 "${PI_HOME:-$HOME/shiguang}"/keys/{admin,hotspot,tls.key,tls.crt} /etc/shiguang/
sudo install -D -m 644 deploy/pi/wifi.py /opt/shiguang/wifi.py
sudo install -m 644 deploy/pi/shiguang-wifi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now shiguang-wifi
```

当 wlan0 持续断开且 eth0 未连接时，约 75 秒后开启 Shiguang-Setup 热点，密码在 keys/hotspot。连接后访问 https://10.42.0.1:8443/ 并填入家庭网络信息和管理密码。热点单次等待约十分钟。更换证书或密码后需同步更新 /etc/shiguang 的副本。

## 验收与回退

在安装目录执行 docker compose ps 和 docker compose exec -T journal python check.py --pdf。不要让两个实例同时使用同一份微信绑定。停止测试实例使用 docker compose down，保留 state、keys 和原设备目录。

工程样机可以通过 PI_PYTHON_HOME 指向已有 python 和 pyenv 的绝对路径，复用本机 shiguang:pi-runtime 镜像。此路径已在 Pi 5 4GB 上验证。完整 Dockerfile 冷构建、断网后真实热点切换和重启恢复仍待实测。该样机内核没有启用 Docker 内存限制。

## 家庭网络免登录浏览

默认要求登录。在安装目录的 .env 中设置 PI_READ_NETWORK 为家庭子网（如 192.168.1.0/24），PI_READ_HOSTS 为逗号分隔的设备 IP 和主机名（不含端口），再运行 docker compose up -d。设置后该网段所有能访问设备的客户端都能查看和下载家庭记录，包括照片原件和语音。访客请使用隔离的网络。管理、微信绑定和写入仍需设备密码。换网时需核对地址和受信任范围。远程接入不能复用此免登录规则。不要将 8766 映射到公网。

## 应用 OTA

开发和打包在电脑完成，树莓派只运行已经构建好的应用。电脑需要 Python 3.11+、Node.js 22.13+、npm、Git、OpenSSH 和 squashfs-tools，Windows 通过 WSL Ubuntu 使用 mksquashfs。设备需要已安装的拾光、Docker Compose 和 squashfs-tools。使用已验证主机身份的 SSH 连接。设备端不需要开放更新端口。

在仓库根目录先运行后端测试并提交改动。pack 从提交中提取文件，独立安装前端依赖、测试、构建，再生成 data/ota 下的应用镜像和 SHA256 文件。部署时使用实际的文件名和设备地址。

```sh
python -m pytest tests -q
python deploy/pi/ota.py pack
python deploy/pi/ota.py push user@device data/ota/couple-版本号.sqfs
python deploy/pi/ota.py rollback user@device
```

push 和 rollback 都可以指定 --dir 指向用户主目录下的另一个安装目录。先在测试实例验收。更新时应用会短暂重启。镜像校验通过后交换应用目录，等待 HTTPS、登录和 PDF 自检，检查失败会尝试恢复上一版。设备仅保留一个回退版本。校验和用于检查文件完整性，只部署自己构建的镜像。

该流程不改变设备系统、配网、密钥、模型、数据库及 Docker 基础环境。requirements-web.txt 不一致时拒绝应用更新。操作涉及数据库格式变化时，需先单独备份与验证迁移。应用回滚不会还原数据库或处理断电恢复。
