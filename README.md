# MinIO Viewer via Tailscale (Docker Compose)

Viewer web (daftar file + preview di sidebar kanan) untuk MinIO. Hanya bisa diakses dari tailnet, tidak ada port yang dibuka ke publik.

## Pasang
1. Pastikan host punya Docker + Compose dan `/dev/net/tun` (`ls /dev/net/tun`).
2. `cp .env.example .env` lalu isi `TS_AUTHKEY` dan kredensial MinIO. `chmod 600 .env`.
3. Kalau perangkat lama bernama `openbot-minio` masih ada di tailnet, hapus dulu di admin console Tailscale (Machines), atau hentikan proses lama. Kalau tidak, nama baru jadi `openbot-minio-1`.
4. `docker compose up -d --build`
5. Buka `http://openbot-minio:8081` dari perangkat yang ada di tailnet yang sama (atau pakai nama MagicDNS lengkap / IP 100.x).

## Operasional
- Log: `docker compose logs -f`
- Update: `docker compose pull && docker compose up -d --build`
- Berhenti: `docker compose down` (data Tailscale tetap di volume `ts-state`)
- Auto-start setelah reboot: sudah diatur lewat `restart: unless-stopped`.

## Catatan
- Tidak ada password: siapa pun di tailnet bisa membuka semua bucket (read-only). Batasi lewat ACL Tailscale kalau tailnet dipakai orang lain.
- Preview gambar dikecilkan (WebP maks 1600 px) dan di-cache di volume `viewer-cache`; tombol "Unduh asli" mengambil file asli.
- Kecepatan: kalau koneksi jatuh ke relay (DERP), buka UDP 41641 di firewall/router host agar Tailscale bisa langsung. Cek dengan `docker compose exec tailscale tailscale status`.
- Untuk mengubah kemampuan lihat/ubah file, edit `viewer/server.py` dan `viewer/index.html`, lalu `docker compose up -d --build viewer`.
