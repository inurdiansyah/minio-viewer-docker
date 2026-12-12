# MinIO Viewer via Tailscale (Docker Compose)

Web viewer (file listing + preview in a right-hand sidebar) for MinIO. Reachable only from the tailnet; no ports are exposed to the public internet.

## Architecture

All three services share a single network namespace owned by `tailscale`, so any port bound inside a container appears as a port on the Tailscale device.

```
MinIO (S3)
   ^  read by rclone
rclone serve webdav  ->  127.0.0.1:8080   internal engine, unreachable from outside
   ^  lsjson + HTTP (Range)
viewer/server.py     ->  0.0.0.0:8081     the only entry point, tailnet only
   ^
http://<tailscale-hostname>:8081/
```

WebDAV is deliberately bound to loopback only. It is not meant to be a human-facing interface; it is the backend the viewer uses for image previews and file downloads (including `Range` support, so downloads resume and video seeks). Exposing WebDAV to the tailnet would let anyone on the tailnet read every bucket without going through the viewer.

Removing WebDAV from the picture means `thumb`/`proxy` must be rewritten on top of `rclone cat`, and `Range` support is lost.

## Install

1. Make sure the host has Docker + Compose and `/dev/net/tun` (`ls /dev/net/tun`).
2. `cp .env.example .env`, then fill in `TS_AUTHKEY` and the MinIO credentials. `chmod 600 .env`.
3. Set `TS_HOSTNAME` in `docker-compose.yml` to whatever you want the device called on your tailnet. If a device with that name already exists on the tailnet, delete it first in the Tailscale admin console (Machines) or stop the old process, otherwise the new device is registered as `<name>-1`.
4. `docker compose up -d --build`
5. Open `http://<TS_HOSTNAME>:8081` from a device on the same tailnet, or use the MagicDNS FQDN (`http://<TS_HOSTNAME>.<your-tailnet>.ts.net:8081`) or the device's `100.x` address.

MinIO credentials are read by rclone directly from the `RCLONE_CONFIG_MINIO_*` variables in `.env`, so there is no `rclone.conf` to create.

## Operations

- Logs: `docker compose logs -f`
- Update: `docker compose pull && docker compose up -d --build`
- Stop: `docker compose down` (Tailscale state persists in the `ts-state` volume)
- Auto-start after reboot: handled by `restart: unless-stopped`.
- Check the device's tailnet address: `docker compose exec tailscale tailscale ip -4`
- Verify WebDAV is listening on loopback only:
  `docker compose exec webdav sh -c 'wget -q -O- --server-response http://127.0.0.1:8080/ 2>&1 | head -1'`
  From any other device, `http://<TS_HOSTNAME>:8080` must fail to connect.

## Notes

- The viewer has no password: anyone on the tailnet can browse every bucket (read-only). Restrict this with Tailscale ACLs if the tailnet is shared.
- Image previews are downscaled (WebP, max 1600 px) and cached in the `viewer-cache` volume; the "Download original" button fetches the original file.
- Speed: if the connection falls back to a relay (DERP), open UDP 41641 on the host firewall/router so Tailscale can connect directly. Check with `docker compose exec tailscale tailscale status`.
- To change what the viewer can list or change, edit `viewer/server.py` and `viewer/index.html`, then `docker compose up -d --build viewer`.
- Do not put Cloudflare Tunnel (or any reverse proxy outside Tailscale) in front of the WebDAV or viewer ports. A tunnel connects straight to the container's Tailscale IP without passing through the tailnet, so anyone on the internet can get in as long as they know the URL — Tailscale never filters that path. If you need a URL, use `tailscale serve`, which stays confined to the tailnet.
