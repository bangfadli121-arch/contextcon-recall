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

## Promote mirror + repo publik + video demo — 6 Des 2026 ~01:17 WIB

- **Promote mirror BERHASIL (tidak dibatalkan)** — `RecallAgent.promote()` kini mirror ke Meko:
  - `recall/store.py`: kolom baru `meko_id TEXT` di tabel memories + migrasi aman untuk DB lama (`PRAGMA table_info` → `ALTER TABLE` bila belum ada; teruji pada DB skema lama) + `set_meko_id()`.
  - `recall/agent.py`: `remember()` menyimpan UUID Meko dari `save_memory`; `promote()` memanggil Meko `memory_promote` pada UUID itu (bila belum ada `meko_id` — mis. memori disimpan saat Meko mati — memori di-mirror dulu baru di-promote). Fail-soft: bila Meko tidak terjangkau, promote lokal tetap berlaku dan trace mencatatnya.
  - **Bukti end-to-end (demo run 6 Des ~01:10 WIB)**: memori #1 `meko_id=95e387aa-…`, trace promote: `memory #1 promoted to collective memory (mirrored to Meko (promoted))`. Verifikasi independen: `memory_get_all` di datapack `demo-shop` TIDAK lagi memuat UUID itu — konsisten dengan semantik Meko (memori yang dipromosikan pindah ke collective learnings), sementara Meko sendiri mengembalikan UUID itu di `updated_ids/inserted_ids` balasan promote.
  - **Tes tetap hijau setelah perubahan**: `tests/test_memory.py` **11/11 PASS**, `tests/test_meko_live.py` **10/10 PASS**, `demo/demo.py` **7/7 PASS** (dijalankan 2x).
  - Catatan: `decide()` dan `log_bug()` belum mirror ke Meko (hanya `remember()` yang mirror) — follow-up, bukan blocker. Demo yang diulang-ulang menumpuk duplikat teks yang sama di Meko (tiap run bikin UUID baru) — Meko tidak dedup teks identik.
- **Repo GitHub publik**: **https://github.com/bangfadli121-arch/contextcon-recall** — HEAD `814d75febe288484b41243ce0f624332d5962384` (saat penulisan bagian ini; commit terakhir di bawah adalah update STATUS.md ini). 13 file: README.md, LICENSE (MIT), RESEARCH.md, STATUS.md, recall/ (4 file), demo/demo.py + demo/transcript.md, tests/ (2 file). TIDAK di-push: `meko-install/`, `demo/store/memory.db`, `__pycache__/`. About repo: homepage = https://www.hackerearth.com/lp/challenges/contextcon, topics: ai-agent, contextcon, hackathon, meko, memory, yugabytedb. Terverifikasi via API publik GitHub (anonim): `private: false`, homepage + topics tampil, HEAD commit terlihat.
- **Halaman resmi HackerEarth TERVERIFIKASI LANGSUNG** 6 Des ~01:20 WIB: https://www.hackerearth.com/lp/challenges/contextcon — hadiah, deadline, checklist, dan kriteria judging cocok dengan RESEARCH.md (lihat RESEARCH.md).
- **Video demo**: `demo-video.mp4` — **147 detik (2:27, < 5 menit)**, 1280×720, H.264, 1,5 MB, TANPA suara. 12 slide terminal (font DejaVu Sans Mono 25px, kontras gelap) dari transkrip demo ASLI: sesi 1 ajari (keputusan + bug + preferensi + promote) → sesi 2 proses baru ingat semuanya + `meko: live` → ask dengan sitasi → bukti mirror promote → checks 7/7 → tes 11/11 + 10/10. Render headless via Playwright + Chromium, digabung ffmpeg. Tanpa kredensial/token di frame mana pun. Durasi terverifikasi via ffprobe.
- **Status Meko live**: server 1.20261126.1 sempat MATI (`meko status` = "isn't running") lalu dinyalakan lagi `meko start` 6 Des ~01:10 WIB; `GET /healthz` → `{"data":{"status":"ok","version":"1.20261126.1"}}`. Server tetap tanpa service — habis VM reboot harus `meko start` lagi.

## Upgrade "layak menang" — 6 Des 2026 ~01:40 WIB (perintah fadli "bikin yang bagus dan buat menang lah")

- **Video demo BARU — rekaman layar interaktif ASLI (bukan slideshow)**: `demo-video.mp4` — **77 detik (1:17, < 5 menit)**, 1280×720, H.264, 1,8 MB, tanpa suara, **0 JS error**. Cara kerja: halaman demo `demo/web/index.html` + server loopback `demo/web/server.py` (stdlib, 127.0.0.1:8931) yang menjalankan CLI Recall SUNGGUHAN (tiap perintah = proses baru, lawan Meko live) + panel Meko yang membaca datapack `demo-shop` sungguhan; direkam Playwright `demo/web/record.mjs` (klik + ketik nyata, `recordVideo`). Isi: reset ke fresh state → sesi 1 ajari (decision + bug + preference + decide + promote #1) → sesi 2 proses BARU: brief menampilkan 4/4 memori + `meko: live` → ask dengan sitasi [#1][#2] → panel Meko: 3 memori ter-mirror + catatan promoted #1 di collective memory → stats + traces (audit trail lengkap dengan cites) → strip akhir "4/4 memories, 0 facts re-pasted". **Diverifikasi sendiri dengan menonton frame kunci** (judul, brief sesi 2, jawaban ask, panel Meko + traces): semua terbaca, tidak ada tumpang tindih layout (perbaikan: clamp baris Meko 2 baris + favicon 204; rekam ulang setelah perbaikan, 0 error).
- **Mirror `decide()` + `log_bug()` ke Meko — SELESAI**: `recall/agent.py` refactor helper `_mirror_save()` (fail-soft) dipakai `remember()` + `decide()` + `log_bug()`; semua jalur tulis kini mendarat di datapack. **Bukti**: `memory_get_all` datapack demo-shop memuat teks decide ("Use SQLite…") + bug ("checkout 500…") + decision + preference.
- **Duplikat Meko dibersihkan**: `demo/clean_meko.py` — datapack demo-shop 10 baris (preference 6x, decision 2x dari demo berulang) → dihapus → demo segar: **3 baris + 1 promoted di collective memory** (promoted memang pindah dari memory_get_all — semantik Meko, bukan bug).
- **Bukti terukur (jujur, dari run nyata — `demo/verify_all.py` → `demo/verified-results.json`)**: memory tests 11/11, Meko live 10/10, demo checks 7/7, sesi 2 recall 4/4, 0 fakta di-paste ulang; latensi mirror Meko save ~30–70 ms / search ~55 ms (5 sampel, server lokal) vs lokal 0,1/0,3 ms. **Tidak ada klaim penghematan token** — tidak ada LLM di entri ini, jadi tidak ada baseline token yang diukur. Semua angka masuk README ("Measured proof") + panel "Verified" di halaman demo.
- **Tes ulang setelah semua perubahan: SEMUA HIJAU** — `tests/test_memory.py` 11/11, `tests/test_meko_live.py` 10/10, `demo/demo.py` 7/7.
- **Repo**: perubahan di-push ke `bangfadli121-arch/contextcon-recall` (lihat bawah). Video mp4 TIDAK masuk repo (seperti sebelumnya — link video dilampirkan terpisah saat submit); source halaman demo + recorder ADA di repo (`demo/web/`).

## Yang BELUM / blocker
1. **Pendaftaran HackerEarth BELUM dilakukan** — butuh nama/email fadli (+ company, LinkedIn, GitHub profile); jangan daftar tanpa perintah. (Bisa belakangan, tidak menghalangi build.)
2. **Submit ke HackerEarth BELUM** — butuh perintah fadli; repo + video sudah siap. Deadline 18 Jan 2027 14:59 WIB.
3. ~~Video demo slideshow terminal~~ SELESAI 6 Des ~01:40 WIB — diganti rekaman layar interaktif asli (77 detik, 0 JS error).
4. ~~Follow-up adapter: `decide()` dan `log_bug()` belum mirror ke Meko~~ SELESAI 6 Des ~01:40 WIB — semua jalur tulis mirror (fail-soft). Sisa minor: `promote()` untuk memori lama tanpa `meko_id` membuat salinan baru di Meko (bukan dedup).

## Langkah berikut (urut)
1. ~~Push repo ke GitHub publik + cek README tampil benar.~~ SELESAI 6 Des ~01:13 WIB.
2. ~~Rekam video demo layar <5 menit (tanpa narasi suara): sesi 1 → sesi 2 ingat (tampilkan juga `meko: live` di brief).~~ SELESAI 6 Des ~01:16 WIB (147 detik).
3. Lapor ke fadli saat siap submit → submit HANYA setelah perintah fadli (tidak ada blanket submit untuk lane non-make.fun). Pendaftaran HackerEarth butuh nama/email fadli.
4. Deadline: 18 Jan 2027 14:59 WIB — masih ~6 minggu, tidak mepet.

## File
- `~/workspace/contextcon/` — RESEARCH.md, README.md, STATUS.md, recall/, demo/, tests/, meko-install/
- Scout: `~/workspace/scout-2026-12-06.md`
