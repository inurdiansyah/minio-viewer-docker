# MinIO Viewer via Tailscale (Docker Compose)

Viewer web (daftar file + preview di sidebar kanan) untuk MinIO. Hanya bisa diakses dari tailnet, tidak ada port yang dibuka ke publik.

## Arsitektur

Ketiga layanan berbagi satu network namespace milik `tailscale`, jadi port yang di-bind di container mana pun terlihat sebagai port perangkat Tailscale.

```
MinIO (S3)
   ^  rclone baca
rclone serve webdav  ->  127.0.0.1:8080   mesin internal, tidak terjangkau dari luar
   ^  lsjson + HTTP (Range)
viewer/server.py     ->  0.0.0.0:8081     satu-satunya pintu masuk, tailnet only
   ^
http://openbot-minio.tail4eb7e6.ts.net:8081/
```

WebDAV sengaja hanya listen di loopback: ia tidak dimaksudkan sebagai antarmuka yang dibuka manusia, melainkan backend yang dipakai viewer untuk preview gambar dan unduh file (termasuk dukungan `Range`, jadi unduh bisa di-resume dan video bisa di-seek). Kalau WebDAV dibuka ke tailnet, siapa pun di tailnet bisa membaca seluruh bucket tanpa lewat viewer.

Membersihkan WebDAV dari persamaan berarti `thumb`/`proxy` harus ditulis ulang memakai `rclone cat`, dan `Range` akan hilang.

## Pasang

1. Pastikan host punya Docker + Compose dan `/dev/net/tun` (`ls /dev/net/tun`).
2. `cp .env.example .env` lalu isi `TS_AUTHKEY` dan kredensial MinIO. `chmod 600 .env`.
3. Kalau perangkat lama bernama `openbot-minio` masih ada di tailnet, hapus dulu di admin console Tailscale (Machines), atau hentikan proses lama. Kalau tidak, nama baru jadi `openbot-minio-1`.
4. `docker compose up -d --build`
5. Buka `http://openbot-minio:8081` dari perangkat yang ada di tailnet yang sama (atau pakai nama MagicDNS lengkap / IP 100.x).

Kredensial MinIO dibaca rclone langsung dari variabel `RCLONE_CONFIG_MINIO_*` di `.env`, jadi tidak ada `rclone.conf` yang perlu dibuat.

## Operasional

- Log: `docker compose logs -f`
- Update: `docker compose pull && docker compose up -d --build`
- Berhenti: `docker compose down` (data Tailscale tetap di volume `ts-state`)
- Auto-start setelah reboot: sudah diatur lewat `restart: unless-stopped`.
- Cek WebDAV hanya listen di loopback:
  `docker compose exec webdav sh -c 'wget -q -O- --server-response http://127.0.0.1:8080/ 2>&1 | head -1'`
  Dari device lain, `http://openbot-minio:8080` harus gagal konek.

## Catatan

- Tidak ada password di viewer: siapa pun di tailnet bisa membuka semua bucket (read-only). Batasi lewat ACL Tailscale kalau tailnet dipakai orang lain.
- Preview gambar dikecilkan (WebP maks 1600 px) dan di-cache di volume `viewer-cache`; tombol "Unduh asli" mengambil file asli.
- Kecepatan: kalau koneksi jatuh ke relay (DERP), buka UDP 41641 di firewall/router host agar Tailscale bisa langsung. Cek dengan `docker compose exec tailscale tailscale status`.
- Untuk mengubah kemampuan lihat/ubah file, edit `viewer/server.py` dan `viewer/index.html`, lalu `docker compose up -d --build viewer`.
- Jangan pakai Cloudflare Tunnel (atau reverse proxy lain di luar Tailscale) untuk meneruskan ke port WebDAV atau viewer. Tunnel menembus langsung ke IP Tailscale container tanpa melewati tailnet, sehingga siapa pun di internet bisa masuk asal tahu URL — Tailscale tidak pernah memfilter jalur itu. Kalau butuh URL, pakai `tailscale serve` yang tetap terkurung dalam tailnet.
