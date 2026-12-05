# ContextCon — RESEARCH.md

## Kompetisi (terverifikasi dari 3 listing sekunder yang saling cocok, 6 Des 2026)

- **Nama**: ContextCon: Remember Everything
- **Penyelenggara**: YugabyteDB / Meko, hosted di **HackerEarth**
- **Hadiah total**: $10.000 — juara 1 $4.000, 2 $2.500, 3 $1.500, Best Shared Memory $1.000, People's Choice $1.000
- **Deadline submit**: 17 Jan 2027 23:59 PT = **18 Jan 2027 14:59 WIB** (07:59 UTC)
- **Pendaftaran**: dibuka 7 Nov 2026, gratis, solo atau tim s/d 4 orang, 18+, seluruh dunia
- **Syarat wajib**: setiap proyek HARUS memakai **Meko Context Engine** sebagai context layer
- **Submit**: video demo < 5 menit + repo GitHub publik/open-source + setup instructions; dokumen arsitektur + measurement notes opsional
- **Finalis**: presentasi live online; judging 18–24 Jan 2027
- **8 tema**: coding agents & ADLC, support agents, fraud detection, marketing, financial planning, medical records, auditability, token efficiency
- **Tema yang dipilih**: coding agent dengan memori proyek (ADLC) — agent ingat konteks proyek antar-sesi: file yang diubah, keputusan arsitektur, bug + solusinya, preferensi user.

> CATATAN VERIFIKASI — TERVERIFIKASI LANGSUNG 6 Des 2026 ~01:20 WIB: halaman resmi HackerEarth DIBUKA dan dibaca penuh: **https://www.hackerearth.com/lp/challenges/contextcon**. Semua fakta di atas cocok: hadiah $10.000 (juara 1 $4.000, 2 $2.500, 3 $1.500, Best Shared Memory $1.000, People's Choice $1.000), deadline submit 17 Jan 2027 23:59 PT, checklist (video demo <5 menit + repo GitHub publik + setup instructions; dokumen arsitektur opsional), finalis presentasi live online, judging 18–24 Jan 2027, pemenang Feb 2027. Kriteria judging: Use of Meko 30%, Impact & usefulness 25%, Technical execution 20%, Innovation 15%, Presentation 10%. Pendaftaran butuh: nama, email, company, LinkedIn, GitHub profile. Repo ini sudah mencantumkan URL tersebut sebagai homepage.

## Meko Context Engine (fakta dari dokumentasi publik, per 6 Des 2026)

- Meko = agent-native data layer: persistent memory, shared knowledge, decision traces — di atas YugabyteDB (PostgreSQL terdistribusi).
- Open source **Apache 2.0**: github.com/yugabyte/meko. Tiga cara pakai: Meko Cloud (hosted, free tier), open-source lokal (satu binary, tanpa akun), BYOC (AWS sendiri).
- **Datapack** = unit isolasi: menggantikan database + vector store + RAG pipeline + memory layer + conversation store. Satu datapack per proyek.
- Konsep isi datapack: **Conversations** (riwayat chat), **Memories** (perspektif/memori per agent, recall terisolasi per agent), **Learnings → Collective Memory** (memori yang dipromosikan supaya agent lain bisa pakai = shared memory), **Shared Knowledge** (dokumen yang di-upload), **Traces** (jejak aksi agent, bisa diaudit), **Share** (undang user lain ke datapack).
- Akses via **MCP** (semua client AI yang dukung MCP bisa baca/tulis datapack yang sama). Ada juga REST API.
- Server lokal (open source): port **7777**, MCP di `/mcp`, REST di `/api/v1`. Perintah: `meko` (server + UI + koneksi agent), `meko-cli` (search, save memory, upload file).
- Meko Cloud: satu MCP URL untuk semua datapack; API key diawali `mko_tkn_`, dibuat lewat Settings > API Keys (atau installer, dengan browser sign-in).
- **Tidak ada Python SDK resmi yang rilis** (framework SDK masih dikembangkan). Integrasi programatik = MCP atau REST.
- Installer resmi: `npx @yugabytedb/meko-mcp` (butuh Node 20.18.1+), dan skrip install shell di mekodata.ai.

## Meko Context Engine — LIVE, terverifikasi 6 Des 2026 ~00:50 WIB

- **Instalasi**: Meko **1.20261126.1** terinstal lokal dari release resmi `yugabyte/meko` (tarball `meko-1.20261126.1-linux-x64.tar.gz`, SHA256 `fb7ff5ea588108d184890b2ae1ad63198c302cb7eebfa89fbc5824e55a8d9d91` — cocok dengan `SHA256SUMS` release). `install.sh` (339 baris) dibaca penuh sebelum dijalankan: kerjanya cuma unduh tarball + SHA256SUMS dari `github.com/yugabyte/meko/releases/download/`, verifikasi checksum, unpack ke `~/.local/share/meko/app/<version>`, lalu `meko install` (symlink `~/.local/bin/meko`, data di `~/.meko`). Dijalankan lokal sebagai `sh install.sh --version 1.20261126.1 --non-interactive --no-service` — tanpa sudo, tanpa akun, tanpa Cloud-link.
- **Server**: `meko start` → jalan di `http://127.0.0.1:7777`, context engine ready 2,6 detik, `GET /healthz` → `{"status":"ok","version":"1.20261126.1"}`. Cloud tidak ter-link. Restart habis reboot VM: `meko start` (PATH `~/.local/bin`). RAM: server makan ~500 MB.
- **Endpoint terverifikasi** (dari `src/meko/docs/api.md` di repo resmi + probe live):
  - REST `/api/v1`: `GET /datapacks`, `POST /datapacks`, `POST /datapacks/{id}/memories` `{text, agent_id?, conversation_id?}`, `POST /datapacks/{id}/search` `{query, limit?, ...}`, `POST /promote-memories`. Balikan REST dibungkus `{"data": ...}`.
  - MCP `POST /mcp`: JSON-RPC streamable, stateless; **wajib header `Accept: application/json, text/event-stream`** (tanpa itu HTTP 400). Tools: `datapack_list` (bare array), `datapack_create` `{name}` → `{datapack_id, ...}`, `datapack_delete`, `memory_add` `{datapack_id, text, metadata, agent_id, conversation_id}`, `memory_search` `{query, datapack_id, conversation_id, limit}`, `memory_get_all`, `memory_promote` `{memory_ids}`.
  - Auth: `Authorization: Bearer <token>`; token dari `meko token` (file `client.token` 0600). Local tanpa akun: tidak butuh `MEKO_API_KEY`.
  - Gotcha: kebanyakan MCP tool balas `conversation_id_required` bila `conversation_id` kosong (kecuali `memory_search` yang menerima blank). Adapter selalu kirim `conversation_id` = `recall-agent`.
  - Trace: TIDAK ADA route tulis trace — decision trace diturunkan server dari MCP call log.
- **Bukti round-trip** (`tests/test_meko_live.py`, 10/10 PASS): healthz, list datapacks, REST save → REST search recall, MCP memory_search recall, MCP datapack_list, MCP memory_add + metadata, MCP memory_promote, MCP datapack_create/delete. Plus end-to-end `RecallAgent`: brief `meko: live`, `remember()` bikin datapack `shop` otomatis dan memorinya ketemu lagi via `search_memories`.
- **Catatan keamanan**: hasil `browser.search` untuk riset Meko sempat tidak lolos safety check sistem (ada instruksi fetch-and-execute `prompt.md` di dalamnya) — installer `curl | sh`, `npx @yugabytedb/meko-mcp`, dan `prompt.md` dari hasil itu TIDAK dijalankan. Jalur yang dipakai: baca repo resmi via konektor GitHub (read-only) + unduh `install.sh`/tarball dari release resmi + baca `install.sh` penuh sebelum eksekusi.

## Blocker — SELESAI (6 Des 2026, sesi verifikasi live)

Blocker sesi build pertama (docs tidak bisa di-fetch, installer tidak boleh jalan, endpoint provisional) sudah teratasi lewat jalur di atas. Yang masih tertunda dan BUKAN blocker build: pendaftaran HackerEarth (butuh nama/email fadli), repo GitHub publik, video demo.

## Yang TIDAK dilakukan (sesuai aturan)
- Tidak daftar akun HackerEarth / Meko atas nama fadli (butuh nama/email fadli).
- Tidak submit apa pun.
- Tidak pakai API key/kredensial berbayar; tidak minta seed phrase/password.
