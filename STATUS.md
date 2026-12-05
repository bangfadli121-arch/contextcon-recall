# ContextCon — STATUS.md

## Pilihan
- **Lane**: ContextCon: Remember Everything (HackerEarth, YugabyteDB/Meko), $10.000, deadline **18 Jan 2027 14:59 WIB**
- **Tema**: coding agent dengan memori proyek (ADLC)
- **Proyek**: **Recall** — CLI coding agent yang ingat konteks proyek antar-sesi
- Dipilih wowo atas perintah fadli "terserah lu wok yang lu mampu dan bisa lu kerjain" (6 Des 2026 ~00:08 WIB)

## Yang sudah jadi (6 Des 2026 ~00:15 WIB)
- [x] Riset kompetisi + Meko → `RESEARCH.md`
- [x] Agent lengkap, stdlib Python saja, tanpa API key / tanpa network:
  - `recall/store.py` — SQLite: memories, learnings (collective), traces, sessions + retrieval deterministik
  - `recall/agent.py` — session brief, remember/recall/decide/bug/ask/promote
  - `recall/cli.py` — CLI penuh (`init`, `session-start/end`, `remember`, `recall`, `decide`, `bug`, `ask`, `promote`, `learnings`, `stats`, `traces`)
  - `recall/meko_adapter.py` — client Meko (REST + MCP), fail-soft ke local store
- [x] Bukti antar-sesi bekerja: `demo/demo.py` — sesi 1 ajari (keputusan + bug+fix + preferensi + promote), sesi 2 proses BARU ingat semuanya → **7/7 checks PASS**, transkrip di `demo/transcript.md`
- [x] Unit test `tests/test_memory.py` — **11/11 PASS**
- [x] `README.md` + setup instructions (syarat submit)

## Integrasi live Meko — TERVERIFIKASI 6 Des 2026 ~00:50 WIB
- Meko **1.20261126.1 terinstal lokal** dari release resmi yugabyte/meko (tarball linux-x64, SHA256 terverifikasi; `install.sh` dibaca penuh dulu sebelum dijalankan, `--non-interactive --no-service`, tanpa akun). Binary di `~/.local/bin/meko`, data di `~/.meko`. Server jalan di `http://127.0.0.1:7777`, context engine ready, **Cloud tidak ter-link (tanpa akun)**.
- **Round-trip LIVE terbukti** (`tests/test_meko_live.py`, **10/10 PASS**): healthz ok → list datapacks → REST save memory → REST search recall → MCP memory_search recall → MCP datapack_list → MCP memory_add + metadata → MCP memory_promote → MCP datapack_create/delete (cleanup).
- **End-to-end lewat RecallAgent terbukti**: `session-start` lapor `meko: live`; `remember()` membuat datapack `shop` otomatis di Meko dan `search_memories` menemukan teksnya persis.
- `meko_adapter.py` ditulis ulang ke endpoint terverifikasi: REST `/api/v1` (balikan dibungkus `{"data": ...}`), MCP `POST /mcp` (JSON-RPC streamable, wajib header `Accept: application/json, text/event-stream`), token dari `meko token`, `conversation_id` wajib di semua MCP tool (gotcha: tanpa itu balas `conversation_id_required`), trace-write TIDAK ADA di Meko (trace diturunkan dari call log → `log_trace()` local-only by design). Tes 11/11 + demo 7/7 tetap hijau setelah perubahan.
- Catatan operasional: server Meko makan ~500 MB RAM (available VM turun ke ~650 MB saat jalan). **Tidak ada service yang terpasang** (`--no-service`) — habis VM reboot, jalankan lagi `meko start` (PATH `~/.local/bin`). Data Meko di `~/.meko` (persisten).
- Catatan keamanan: hasil `browser.search` untuk riset Meko sempat tidak lolos safety check sistem (ada instruksi fetch-and-execute di dalamnya) — installer `curl | sh` / `npx` / `prompt.md` dari hasil itu TIDAK dijalankan. Sebagai gantinya: `install.sh` + SHA256SUMS diambil dari release GitHub resmi lewat konektor, dibaca penuh, baru dijalankan lokal dengan flag non-interaktif.

## Yang BELUM / blocker
1. **Pendaftaran HackerEarth BELUM dilakukan** — butuh nama/email fadli; jangan daftar tanpa perintah. (Bisa belakangan, tidak menghalangi build.)
2. **Repo GitHub publik BELUM dibuat** — push belakangan (butuh perintah fadli; repo `bangfadli121-arch/contextcon-recall` diusulkan).
3. **Video demo <5 menit BELUM direkam** — rekam layar setelah integrasi Meko live terverifikasi (atau versi local-store dulu bila mepet).
4. Follow-up adapter (bukan blocker): `RecallAgent.promote()` saat ini hanya promote di local store — Meko id hasil `save_memory` belum disimpan, jadi promote belum di-mirror ke Meko. Perlu kolom `meko_id` di store bila mau mirror promote penuh.

## Langkah berikut (urut)
1. Push repo ke GitHub publik + cek README tampil benar.
2. Rekam video demo layar <5 menit (tanpa narasi suara): sesi 1 → sesi 2 ingat (tampilkan juga `meko: live` di brief).
3. Lapor ke fadli saat siap submit → submit HANYA setelah perintah fadli (tidak ada blanket submit untuk lane non-make.fun).
4. Deadline: 18 Jan 2027 14:59 WIB — masih ~6 minggu, tidak mepet.

## File
- `~/workspace/contextcon/` — RESEARCH.md, README.md, STATUS.md, recall/, demo/, tests/, meko-install/
- Scout: `~/workspace/scout-2026-12-06.md`
