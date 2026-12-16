# ORDERDESK
## Product Concept Document

**Document Type:** Product Concept  
**Version:** 1.0  
**Status:** Initial Concept  
**Product Category:** AI-powered B2B Order Operations  
**Working Name:** OrderDesk

---

# 1. Executive Summary

OrderDesk adalah platform AI-powered order operations yang mengotomatisasi proses penerimaan, pemahaman, validasi, dan pemrosesan pesanan pelanggan B2B.

Produk ini ditujukan terutama kepada distributor dan bisnis B2B yang menerima pesanan melalui berbagai kanal komunikasi, khususnya WhatsApp.

Dalam proses bisnis konvensional, pelanggan mengirimkan pesanan melalui pesan teks, voice note, foto, atau dokumen. Staf administrasi kemudian harus memahami permintaan tersebut, mencari produk di katalog, memeriksa harga dan ketersediaan stok, mengklarifikasi informasi yang tidak lengkap, memasukkan pesanan ke sistem penjualan, dan mengirimkan konfirmasi kepada pelanggan.

OrderDesk mengambil alih sebagian besar pekerjaan tersebut melalui autonomous AI agent yang mampu menjalankan workflow dari awal hingga selesai.

Pelanggan tetap menggunakan kanal komunikasi yang sudah familiar. Perusahaan tetap menggunakan sistem penjualan, inventaris, dan akuntansi yang telah dimiliki. OrderDesk bertindak sebagai intelligent operational layer di antara keduanya.

Sistem tidak hanya merespons pesan, tetapi juga dapat menjalankan pekerjaan lanjutan, menunggu balasan, melakukan klarifikasi, memantau status transaksi, dan mengambil tindakan berikutnya berdasarkan kondisi serta kebijakan bisnis.

**Core proposition:**

OrderDesk mengubah percakapan pelanggan menjadi pesanan bisnis yang tervalidasi dan siap diproses, tanpa mengharuskan perusahaan mengganti sistem operasional yang sudah digunakan.

# 2. Product Vision

Menjadi autonomous order operations platform yang memungkinkan bisnis B2B memproses pesanan pelanggan secara lebih cepat, konsisten, dan efisien tanpa harus terus-menerus menambah pekerjaan administratif.

OrderDesk ingin menghilangkan kesenjangan antara komunikasi pelanggan yang tidak terstruktur dan sistem operasional bisnis yang membutuhkan data terstruktur.

Dalam jangka panjang, OrderDesk tidak hanya menerima pesanan, tetapi juga membantu mengelola seluruh siklus operasional pesanan, mulai dari permintaan awal sampai pemenuhan dan tindak lanjut setelah transaksi.

# 3. Problem Statement

## 3.1. Current Situation

Banyak bisnis B2B menggunakan kanal komunikasi seperti WhatsApp untuk menerima pesanan dari pelanggan.

Kanal ini populer karena mudah digunakan, cepat, dan sudah menjadi bagian dari kebiasaan komunikasi pelanggan.

Namun, pesan yang diterima biasanya tidak memiliki struktur yang konsisten.

Contoh pesan pelanggan:

- "Bang, kirim beras premium 5 karung."
- "Minyak yang kemarin 2 dus, gula tambah 3."
- "Tolong ulang order minggu lalu, tapi minyaknya jadi 5 dus."
- Voice note berisi daftar produk dan kuantitas.
- Foto daftar belanja atau purchase order.

Sementara itu, sistem penjualan perusahaan membutuhkan informasi terstruktur seperti customer ID, SKU, quantity, unit, price, warehouse, dan delivery information.

Akibatnya, staf administrasi harus menjadi penghubung manual antara komunikasi pelanggan dan sistem transaksi.

## 3.2. Operational Pain Points

**Manual order interpretation**

Staf harus membaca pesan, mendengarkan voice note, atau memeriksa dokumen untuk memahami permintaan pelanggan.

**Product identification**

Pelanggan sering menggunakan nama informal, singkatan, nama merek, atau istilah yang berbeda dari nama resmi dalam katalog.

**Repeated data lookup**

Staf harus mencari informasi produk, harga khusus pelanggan, ketersediaan stok, dan ketentuan transaksi.

**Repeated data entry**

Informasi yang sudah diterima melalui WhatsApp harus dimasukkan kembali ke spreadsheet atau aplikasi penjualan.

**Order clarification**

Informasi yang tidak lengkap atau ambigu mengharuskan staf menghubungi pelanggan kembali.

**Operational delays**

Pesanan dapat menumpuk ketika volume permintaan meningkat atau staf tidak tersedia.

**Order processing errors**

Kesalahan dalam identifikasi produk, kuantitas, satuan, harga, maupun alamat dapat menyebabkan kesalahan transaksi.

## 3.3. Core Problem

Masalah utama bukan karena bisnis menggunakan WhatsApp.

Masalahnya adalah proses mengubah komunikasi yang tidak terstruktur menjadi transaksi bisnis masih sangat bergantung pada pekerjaan administratif manusia.

OrderDesk dirancang untuk mengotomatisasi proses transformasi tersebut.

Catatan: frekuensi dan besarnya setiap masalah masih merupakan hipotesis produk yang perlu divalidasi melalui calon pengguna.

# 4. Target Market

## 4.1. Primary Target Market

Distributor B2B skala kecil hingga menengah yang melayani pemesanan berulang dari toko, reseller, atau pelanggan bisnis.

Karakteristik bisnis yang ditargetkan:

- Memiliki katalog produk dengan SKU yang relatif jelas.
- Memiliki pelanggan bisnis yang melakukan pemesanan berulang.
- Menerima sebagian besar pesanan melalui WhatsApp.
- Memiliki staf administrasi atau sales yang menangani order.
- Menggunakan spreadsheet, software penjualan, accounting software, atau ERP.
- Mengalami pekerjaan berulang dalam pemrosesan pesanan.

## 4.2. Potential Business Segments

Segmen awal yang dapat dieksplorasi:

1. Distributor bahan pangan kering.
2. Distributor produk kebersihan.
3. Distributor perlengkapan toko.
4. Distributor perlengkapan restoran.
5. Distributor kebutuhan kantor.
6. Distributor produk rumah tangga.

Prioritas awal diberikan kepada bisnis dengan produk yang memiliki identitas dan satuan relatif konsisten serta pola pembelian berulang.

## 4.3. Buyer Personas

**Business Owner**

Bertanggung jawab terhadap efisiensi operasional dan biaya tenaga kerja. Berkepentingan mengurangi pekerjaan administratif serta meningkatkan kapasitas pemrosesan pesanan.

**Sales or Operations Manager**

Bertanggung jawab terhadap kelancaran proses pemesanan, kualitas pelayanan pelanggan, dan koordinasi staf.

**Order Administration Staff**

Pengguna operasional yang saat ini menerima pesan, memeriksa produk, membuat pesanan, dan mengirimkan konfirmasi.

## 4.4. Ideal Customer Profile

Calon pelanggan ideal memiliki kondisi berikut:

- Volume pesanan cukup tinggi untuk membuat pekerjaan administrasi terasa signifikan.
- Pelanggan sering membeli produk yang sama.
- Memiliki katalog produk yang dapat diekspor.
- Memiliki sumber data harga dan stok yang dapat diakses.
- Menggunakan kanal komunikasi yang dapat diintegrasikan.
- Bersedia memberikan akses terbatas ke data operasional yang diperlukan.

OrderDesk bukan prioritas untuk bisnis dengan volume pesanan sangat rendah, produk yang sepenuhnya custom, atau data produk dan harga yang tidak memiliki struktur sama sekali.

# 5. Product Positioning

OrderDesk bukan chatbot WhatsApp biasa.

OrderDesk bukan pula pengganti ERP, CRM, inventory management, atau accounting software.

OrderDesk merupakan lapisan otomatisasi operasional yang menghubungkan komunikasi pelanggan dengan sistem transaksi perusahaan.

**Positioning statement:**

For B2B distributors that receive customer orders through messaging channels, OrderDesk is an autonomous order operations platform that transforms unstructured customer requests into validated sales orders and manages the subsequent workflow.

Unlike conventional chatbots, OrderDesk does not stop after responding to a customer. It can execute business actions through authorized integrations, manage long-running tasks, and handle operational exceptions.

## 5.1. Core Differentiation

1. **Conversation-to-transaction:** Mengubah pesan bebas menjadi data pesanan yang terstruktur.
2. **Business-aware processing:** Memahami katalog, SKU, satuan, harga, stok, dan ketentuan pelanggan.
3. **Autonomous workflow:** Dapat melanjutkan pekerjaan setelah klarifikasi atau menerima event baru.
4. **Existing-system integration:** Bekerja bersama sistem operasional yang sudah digunakan.
5. **Controlled autonomy:** Tindakan agent dibatasi oleh kebijakan dan wewenang bisnis.
6. **Operational accountability:** Setiap tindakan memiliki status, riwayat, dan audit trail.

# 6. Product Scope

OrderDesk memiliki tiga lapisan kemampuan.

## 6.1. Order Processing

Kemampuan utama untuk menerima dan memproses pesanan.

- Omnichannel order intake, dengan WhatsApp sebagai kanal awal.
- Customer identification.
- Message understanding.
- Voice transcription.
- Image and document extraction.
- Product and SKU matching.
- Unit normalization.
- Price validation.
- Inventory validation.
- Customer-specific pricing.
- Promotion validation.
- Order clarification.
- Quotation generation.
- Customer confirmation.
- Sales order creation.

## 6.2. Order Lifecycle Management

Kemampuan untuk mengelola pesanan setelah transaksi dibuat.

- Order status monitoring.
- Payment status monitoring.
- Fulfillment status monitoring.
- Delivery status updates.
- Customer notifications.
- Order modification handling.
- Cancellation handling.
- Exception management.

## 6.3. Order Intelligence

Kemampuan tambahan untuk membantu bisnis memahami perilaku pemesanan.

- Repeat order detection.
- Reorder suggestions.
- Customer purchase patterns.
- Order frequency analysis.
- Customer demand trends.
- Product demand insights.
- Customer inactivity detection.

Order Intelligence merupakan pengembangan lanjutan dan bukan persyaratan MVP.

# 7. End-to-End User Journey

## 7.1. Business Onboarding

Sebelum menerima pesanan, perusahaan menghubungkan sumber data operasionalnya.

Data yang diperlukan:

| Data | Contoh | Fungsi |
|---|---|---|
| Product catalog | SKU, nama produk, merek | Identifikasi produk |
| Product aliases | Nama pendek, singkatan | Memahami istilah pelanggan |
| Unit conversion | 1 dus = 12 botol | Normalisasi kuantitas |
| Customer master | Customer ID, nomor WhatsApp | Identifikasi pelanggan |
| Price list | Harga berdasarkan pelanggan | Validasi harga |
| Inventory | SKU, gudang, stok | Validasi ketersediaan |
| Promotion rules | Diskon dan bonus | Validasi promosi |
| Credit terms | Limit dan jatuh tempo | Validasi transaksi |
| Delivery rules | Area dan jadwal | Informasi pengiriman |

Sumber data dapat diperoleh melalui:

- API integration.
- CSV/Excel import.
- Database connector.
- Webhook dari sistem sumber.

Data master sebaiknya tetap dikelola oleh sistem utama perusahaan.

OrderDesk tidak boleh mengharuskan pengguna memelihara katalog, stok, dan harga secara manual di dua tempat.

## 7.2. Customer Sends an Order

Pelanggan mengirim pesanan melalui WhatsApp.

Contoh:

"Bang, kirim beras premium 5 karung, minyak 2 dus, gula 3 sak. Kirim besok."

OrderDesk menerima pesan melalui WhatsApp Business Platform dan membuat sebuah order processing task.

Setiap task memiliki identitas, customer reference, conversation reference, timestamp, dan status workflow.

## 7.3. Customer Identification

Sistem mengidentifikasi pelanggan berdasarkan nomor WhatsApp dan mencocokkannya dengan customer master.

Setelah pelanggan dikenali, OrderDesk mengambil data yang relevan:

- Customer account.
- Delivery address.
- Customer-specific price list.
- Purchase history.
- Credit terms.
- Preferred warehouse.
- Applicable business rules.

Jika pelanggan tidak dapat dikenali, sistem meminta verifikasi atau mengarahkan proses ke staf.

## 7.4. Order Interpretation

AI agent mengubah pesan menjadi struktur pesanan.

Contoh hasil ekstraksi:

| Product | SKU | Quantity | Unit |
|---|---|---:|---|
| Beras Premium 5 kg | BR001 | 5 | Karung |
| Minyak Goreng 1 L | MY002 | 2 | Dus |
| Gula Pasir 1 kg | GL003 | 3 | Sak |

Sistem menggunakan kombinasi:

- Natural language understanding.
- Speech-to-text.
- OCR.
- Exact product matching.
- Alias matching.
- Semantic search.
- Purchase history.

LLM dapat mengusulkan identitas produk, tetapi SKU final harus berasal dari katalog resmi.

Jika identitas produk ambigu, sistem harus meminta klarifikasi.

## 7.5. Order Validation

Setelah item dikenali, OrderDesk melakukan validasi menggunakan sumber data resmi.

Pemeriksaan meliputi:

**Product validation:** Memastikan SKU benar-benar terdaftar.

**Price validation:** Mengambil harga sesuai customer price list dan aturan promosi.

**Inventory validation:** Memeriksa ketersediaan stok dari sumber inventaris.

**Unit conversion:** Mengubah satuan pelanggan menjadi satuan penjualan yang valid.

**Credit validation:** Memeriksa batas kredit dan status pelanggan jika data tersedia.

**Delivery validation:** Memeriksa alamat, wilayah, jadwal, dan ketentuan pengiriman jika didukung sistem sumber.

Perhitungan harga, diskon, pajak, dan kuantitas harus dilakukan oleh backend deterministik, bukan diserahkan kepada LLM.

## 7.6. Clarification

Jika ditemukan informasi yang tidak lengkap atau tidak valid, agent menghubungi pelanggan.

Contoh:

"Minyak Goreng Premium tersedia dalam ukuran 1 L dan 2 L. Yang kamu maksud ukuran 1 L atau 2 L?"

Atau:

"Stok beras premium saat ini hanya tersedia 3 karung. Apakah ingin melanjutkan dengan 3 karung atau membatalkan item tersebut?"

Agent menyimpan draft order, menunggu balasan, kemudian melanjutkan workflow setelah menerima respons.

## 7.7. Quotation Generation

Setelah seluruh item tervalidasi, OrderDesk menghasilkan ringkasan pesanan.

Informasi yang ditampilkan:

- Produk.
- SKU atau identitas produk.
- Kuantitas.
- Satuan.
- Harga satuan.
- Diskon.
- Pajak jika relevan.
- Ongkos kirim jika tersedia.
- Total transaksi.
- Estimasi pengiriman jika tersedia.

Pelanggan dapat memeriksa dan menyetujui pesanan.

## 7.8. Customer Confirmation

OrderDesk meminta persetujuan eksplisit pelanggan sebelum transaksi dibuat.

Perubahan dari pelanggan harus memicu validasi ulang terhadap informasi yang terdampak.

Persetujuan harus dapat ditelusuri melalui pesan atau mekanisme konfirmasi yang tercatat.

## 7.9. Sales Order Creation

Setelah pelanggan menyetujui pesanan, OrderDesk mengirimkan transaksi ke sistem penjualan melalui integrasi yang diizinkan.

Jika API belum tersedia, sistem dapat menghasilkan CSV atau Excel yang siap diimpor.

Sistem harus memiliki:

- Unique order identifier.
- Idempotency mechanism.
- Duplicate detection.
- Transaction status tracking.
- Error handling.
- Source system reference.
- Audit trail.

Jika respons API tidak jelas, sistem harus memeriksa apakah transaksi telah tersimpan sebelum mencoba mengulang permintaan.

## 7.10. Order Lifecycle Monitoring

Setelah sales order dibuat, OrderDesk dapat memantau status transaksi.

Status konseptual:

1. Draft.
2. Awaiting customer confirmation.
3. Confirmed.
4. Submitted.
5. Processing.
6. Awaiting payment, jika berlaku.
7. Ready for dispatch.
8. In delivery.
9. Delivered.
10. Closed.

Status harus dipetakan ke status aktual dari sistem sumber. OrderDesk tidak boleh mengarang bahwa barang telah dikirim atau pembayaran sudah diterima.

Jika terdapat perubahan status, sistem dapat mengirim pembaruan kepada pelanggan.

# 8. Autonomous Agent Design

## 8.1. Agent Philosophy

OrderDesk dirancang sebagai autonomous workflow agent, bukan chatbot yang hanya menghasilkan respons.

Agent memiliki tujuan operasional, dapat menggunakan tools, membaca hasil tindakan, menentukan langkah berikutnya, menunggu event, dan melanjutkan pekerjaan sampai workflow mencapai status akhir.

Autonomy berarti sistem dapat menangani pekerjaan rutin tanpa pengawasan terus-menerus, bukan berarti sistem bebas melakukan semua tindakan.

## 8.2. Agent Responsibilities

Agent bertanggung jawab untuk:

- Memahami permintaan pelanggan.
- Menentukan informasi yang dibutuhkan.
- Mengidentifikasi produk.
- Meminta klarifikasi.
- Memanggil tools bisnis.
- Menjelaskan hasil validasi.
- Mengirim quotation.
- Memproses revisi.
- Melanjutkan workflow setelah balasan.
- Menangani kondisi pengecualian.
- Menyampaikan status pekerjaan.

## 8.3. Agent Tools

Tools yang dapat digunakan agent meliputi:

| Tool | Fungsi |
|---|---|
| get_customer | Mengambil data pelanggan |
| search_products | Mencari produk dalam katalog |
| get_product_details | Mengambil informasi produk |
| get_price | Mengambil harga resmi |
| check_inventory | Memeriksa stok |
| convert_unit | Mengonversi satuan |
| validate_credit | Memeriksa status kredit |
| calculate_order | Menghitung total transaksi |
| create_quotation | Membuat quotation |
| send_message | Mengirim pesan |
| update_order_draft | Memperbarui draft |
| create_sales_order | Membuat transaksi |
| get_order_status | Mengambil status pesanan |
| escalate_task | Mengarahkan pekerjaan ke manusia |

Setiap tool memiliki input schema, output schema, permission, serta validasi.

Agent tidak boleh memiliki akses langsung yang tidak terbatas ke database atau sistem transaksi.

## 8.4. Durable Workflow

OrderDesk harus mendukung pekerjaan yang berlangsung dalam waktu lama.

Contoh:

1. Pelanggan mengirim pesanan pukul 22.00.
2. Agent mengidentifikasi dua item.
3. Agent menemukan satu produk ambigu.
4. Agent meminta klarifikasi.
5. Workflow disimpan dengan status `waiting_for_customer`.
6. Pelanggan membalas pukul 07.30.
7. Webhook menerima balasan.
8. Workflow dilanjutkan.
9. Agent menyelesaikan validasi.
10. Quotation dikirim.
11. Pelanggan menyetujui.
12. Sales order dibuat.

Workflow tidak bergantung pada conversation memory LLM.

Status, konteks, deadline, hasil tool, dan langkah berikutnya harus disimpan secara persisten.

## 8.5. Workflow Terminal States

Setiap pekerjaan harus mencapai status akhir yang eksplisit.

| Status | Makna |
|---|---|
| Completed | Tugas berhasil diselesaikan |
| Cancelled | Pelanggan membatalkan |
| Expired | Tidak ada respons hingga batas waktu |
| Blocked | Terdapat hambatan teknis atau operasional |
| Human required | Memerlukan keputusan manusia |
| Failed | Terjadi kegagalan yang tidak dapat dipulihkan secara otomatis |

Sistem tidak boleh mengklaim tugas selesai hanya karena agent sudah berhenti menghasilkan respons.

# 9. Autonomy and Permission Model

OrderDesk menggunakan bounded autonomy.

Perusahaan dapat menentukan tindakan apa saja yang boleh dilakukan agent tanpa persetujuan manusia.

## 9.1. Autonomy Levels

**Level 0: Assist**

Agent hanya membaca pesan dan menghasilkan draft pesanan.

**Level 1: Conversational**

Agent dapat mengklarifikasi informasi dan berkomunikasi dengan pelanggan.

**Level 2: Transactional**

Agent dapat membuat quotation dan memproses order setelah persetujuan pelanggan.

**Level 3: Operational**

Agent dapat memantau status pembayaran, fulfillment, dan pengiriman serta mengirim pembaruan.

**Level 4: Policy-Based Autonomy**

Agent dapat menjalankan pesanan rutin secara otomatis selama seluruh kondisi bisnis dan batas kewenangan terpenuhi.

## 9.2. Permission Policies

Contoh kebijakan:

- Maksimum nilai transaksi otomatis: Rp5.000.000.
- Diskon otomatis: hanya sesuai promotion rules.
- Pelanggan harus berstatus aktif.
- Tidak boleh ada credit hold.
- Semua SKU harus valid.
- Seluruh item harus memiliki stok yang cukup.
- Harga harus berasal dari price list resmi.
- Pengiriman harus berada dalam area yang didukung.

Nilai batas di atas merupakan contoh konfigurasi, bukan ketentuan tetap produk.

## 9.3. Human Approval

Persetujuan manusia diperlukan untuk:

- Pelanggan baru yang belum terverifikasi.
- Diskon khusus di luar aturan.
- Perubahan harga.
- Transaksi yang melampaui batas.
- Credit override.
- Penggantian produk yang tidak memiliki aturan substitusi.
- Perubahan transaksi setelah fulfillment dimulai.
- Konflik data sumber.

Setiap approval harus memiliki identitas pemberi persetujuan, timestamp, alasan, dan tindakan yang disetujui.

# 10. System Architecture Concept

OrderDesk terdiri dari beberapa lapisan utama.

## 10.1. Channel Layer

Bertanggung jawab menerima dan mengirim komunikasi.

Komponen awal:

- WhatsApp Business Platform.
- Webhook receiver.
- Media retrieval.
- Message delivery service.

Kanal lain seperti email dan web chat dapat ditambahkan setelah MVP.

## 10.2. Application Layer

Menangani aplikasi utama.

- Customer management.
- Product catalog reference.
- Order workspace.
- Conversation management.
- Order dashboard.
- Human approval interface.
- Configuration management.

## 10.3. AI Agent Layer

Menangani pemahaman dan pengambilan keputusan berbasis konteks.

- Message interpretation.
- Product matching assistance.
- Intent classification.
- Clarification planning.
- Tool selection.
- Exception interpretation.
- Response generation.

## 10.4. Business Logic Layer

Menjadi sumber kebenaran untuk perhitungan dan aturan transaksi.

- Product validation.
- Price calculation.
- Unit conversion.
- Promotion validation.
- Inventory validation.
- Credit policy.
- Transaction validation.
- Permission enforcement.

## 10.5. Workflow Layer

Mengatur pekerjaan jangka panjang.

- Workflow state.
- Event handling.
- Scheduling.
- Retry mechanism.
- Timeout handling.
- Task resumption.
- Escalation.
- Idempotency.

## 10.6. Integration Layer

Menghubungkan OrderDesk dengan sistem perusahaan.

- ERP connectors.
- Inventory connectors.
- Accounting software connectors.
- CRM connectors.
- CSV/Excel import and export.
- Webhook integrations.

## 10.7. Data and Audit Layer

Menyimpan data operasional OrderDesk.

- Customer references.
- Conversation records.
- Order drafts.
- Sales order references.
- Workflow states.
- Tool execution logs.
- Approval records.
- Audit events.

Data transaksi utama tetap berada pada sistem sumber perusahaan jika integrasi tersedia.

# 11. Integration Strategy

Integrasi merupakan faktor penting dalam keberhasilan OrderDesk.

Produk harus menghindari kebutuhan untuk mengganti sistem existing atau memasukkan data yang sama berulang kali.

## 11.1. Integration Modes

**API Integration**

Pilihan ideal untuk sistem yang menyediakan API resmi.

**CSV/Excel Integration**

Digunakan untuk bisnis yang belum memiliki API atau sistem operasional yang sederhana.

**Webhook Integration**

Digunakan untuk menerima perubahan status dari sistem eksternal.

**Manual Export**

Fallback untuk sistem yang belum dapat diintegrasikan.

## 11.2. Integration Principles

1. Sistem sumber tetap menjadi source of truth.
2. Data yang dibaca harus memiliki waktu sinkronisasi.
3. Harga dan stok harus diperiksa kembali sebelum transaksi dibuat.
4. Setiap integrasi memiliki mekanisme retry.
5. Kegagalan integrasi harus terlihat oleh pengguna.
6. Data yang tidak tersedia tidak boleh ditebak oleh AI.
7. Integrasi tidak boleh mengharuskan staf menginput ulang informasi yang sudah tersedia.

# 12. AI Reliability and Safety

Keandalan transaksi merupakan prioritas utama.

OrderDesk tidak boleh mengandalkan LLM sebagai sumber kebenaran untuk data bisnis.

## 12.1. Source of Truth

| Informasi | Sumber kebenaran |
|---|---|
| Product identity | Product catalog |
| SKU | Product catalog |
| Price | Official price list |
| Inventory | Inventory system |
| Unit conversion | Configured business rules |
| Customer identity | Customer master |
| Credit status | Accounting/ERP |
| Payment status | Payment gateway/accounting |
| Delivery status | Logistics/ERP |

## 12.2. Hallucination Prevention

- Structured output dengan schema validation.
- Product lookup melalui katalog resmi.
- Price lookup melalui business tools.
- Deterministic calculation.
- Confidence thresholds.
- Explicit clarification.
- Permission validation.
- Evidence-linked responses.
- Tool output verification.
- Audit logging.

AI boleh memahami dan mengusulkan. Backend harus memvalidasi sebelum tindakan bisnis dijalankan.

## 12.3. Failure Handling

Contoh kondisi kegagalan:

- WhatsApp webhook gagal.
- Pesan duplikat.
- Product matching tidak pasti.
- Inventory API tidak tersedia.
- Harga berubah setelah quotation.
- Sales order berhasil dibuat tetapi respons API timeout.
- Pelanggan mengubah pesanan.
- Sistem eksternal mengembalikan data tidak konsisten.

Setiap kondisi harus memiliki mekanisme penanganan yang jelas.

Untuk transaksi, sistem harus menghindari pengulangan tindakan yang dapat menghasilkan order ganda.

# 13. Product Interface

OrderDesk memiliki dua pengalaman utama.

## 13.1. Customer Experience

Pelanggan tetap menggunakan WhatsApp.

Mereka dapat:

- Mengirim pesanan.
- Mengirim voice note.
- Mengirim foto atau dokumen.
- Menjawab pertanyaan agent.
- Memeriksa quotation.
- Mengonfirmasi pesanan.
- Meminta perubahan.
- Memeriksa status order.

Tidak perlu mempelajari aplikasi baru untuk melakukan pemesanan.

## 13.2. Business Dashboard

Dashboard digunakan oleh staf dan manajer untuk mengawasi operasi.

Modul konseptual:

**Overview**

Ringkasan volume order, status, dan pekerjaan yang membutuhkan perhatian.

**Live Orders**

Daftar seluruh pesanan yang sedang diproses.

**Conversations**

Riwayat komunikasi pelanggan dan aktivitas agent.

**Approval Queue**

Daftar tindakan yang membutuhkan persetujuan manusia.

**Exceptions**

Pesanan yang mengalami masalah atau tidak dapat diproses otomatis.

**Customers**

Informasi pelanggan dan referensi data dari sistem utama.

**Products**

Informasi katalog yang digunakan untuk pencocokan.

**Automation Policies**

Konfigurasi batas otonomi dan aturan bisnis.

**Integrations**

Status koneksi dengan WhatsApp dan sistem eksternal.

**Activity and Audit Logs**

Riwayat tindakan agent dan pengguna.

# 14. MVP Definition

MVP difokuskan pada satu workflow inti:

**WhatsApp Customer Message → Validated Order → Customer Confirmation → Sales Order Creation**

## 14.1. MVP Features

1. Satu perusahaan atau tenant.
2. Satu nomor WhatsApp test.
3. Product catalog import.
4. Customer master import.
5. Product aliases.
6. Unit conversion rules.
7. Customer identification.
8. Text message processing.
9. Voice note transcription.
10. SKU matching.
11. Price validation.
12. Inventory validation menggunakan data demo atau sumber yang terhubung.
13. Order clarification.
14. Quotation generation.
15. Customer confirmation.
16. Sales order creation dalam sistem internal MVP.
17. Order dashboard.
18. Conversation history.
19. Workflow state persistence.
20. Basic human approval.

## 14.2. Out of Scope for MVP

- Multi-channel support.
- Multi-warehouse optimization.
- Full ERP replacement.
- Accounting system.
- Payment gateway.
- Delivery fleet management.
- Automated credit management.
- Complex promotion engine.
- Advanced forecasting.
- Full CRM.
- Fully autonomous order lifecycle.
- Supplier or customer marketplace.

## 14.3. MVP Demonstration Scenario

Demo utama menggunakan sebuah distributor fiktif dengan:

- 100 produk.
- 20 pelanggan.
- Beberapa customer-specific price lists.
- Produk dengan nama informal.
- Beberapa unit conversion rules.
- Data stok.
- Skenario produk habis.
- Skenario produk ambigu.

Tiga skenario demo:

**Scenario A: Normal Order**

Pelanggan mengirim pesanan yang seluruh item-nya valid. Agent memproses pesanan, memeriksa harga dan stok, mengirim quotation, menerima persetujuan, dan membuat sales order.

**Scenario B: Ambiguous Product**

Pelanggan menyebut produk yang memiliki dua kemungkinan SKU. Agent meminta klarifikasi, kemudian melanjutkan workflow setelah pelanggan menjawab.

**Scenario C: Insufficient Stock**

Pelanggan memesan barang melebihi stok tersedia. Agent mengidentifikasi kekurangan stok dan menawarkan opsi yang diperbolehkan.

Demo harus memperlihatkan bahwa agent menggunakan data dan melakukan tindakan, bukan hanya menghasilkan jawaban percakapan.

# 15. Business Model

## 15.1. Revenue Model

OrderDesk dapat menggunakan kombinasi:

**Initial Setup Fee**

Biaya onboarding, konfigurasi, dan integrasi awal.

**Monthly Subscription**

Biaya langganan berdasarkan skala penggunaan dan fitur.

**Usage-Based Pricing**

Biaya tambahan berdasarkan volume order atau pemrosesan tertentu jika diperlukan.

## 15.2. Pricing Dimensions

Faktor yang dapat digunakan untuk menentukan harga:

- Jumlah order per bulan.
- Jumlah cabang.
- Jumlah kanal komunikasi.
- Jumlah integrasi.
- Fitur automation.
- Volume dokumen atau voice processing.

Harga belum ditetapkan dan perlu divalidasi melalui calon pelanggan.

## 15.3. Value Proposition for Buyers

OrderDesk harus dijual berdasarkan dampak operasional:

- Mengurangi waktu pemrosesan pesanan.
- Mengurangi input data berulang.
- Meningkatkan kapasitas pemrosesan order.
- Mengurangi kesalahan transaksi.
- Mempercepat respons pelanggan.
- Mengurangi pekerjaan follow-up manual.
- Memperbaiki visibilitas status pesanan.

# 16. Success Metrics

Keberhasilan OrderDesk tidak diukur dari jumlah pesan yang dijawab atau jumlah token yang digunakan.

Metrik utama:

| Metric | Definition |
|---|---|
| Order Processing Time | Waktu dari pesan pertama sampai sales order dibuat |
| Straight-Through Processing Rate | Persentase order yang selesai tanpa intervensi manusia |
| SKU Matching Accuracy | Ketepatan identifikasi produk |
| Quantity Accuracy | Ketepatan ekstraksi kuantitas dan satuan |
| Price Accuracy | Ketepatan harga terhadap sumber resmi |
| Order Error Rate | Persentase transaksi yang membutuhkan koreksi |
| Human Intervention Rate | Persentase order yang memerlukan intervensi |
| Order Completion Rate | Persentase workflow yang mencapai status akhir |
| Customer Response Time | Waktu sampai pelanggan menerima respons |
| Integration Reliability | Keberhasilan sinkronisasi dan transaksi |

Metrik paling penting:

**Straight-Through Processing Rate dengan tingkat kesalahan transaksi yang tetap rendah.**

Otomatisasi yang tinggi tidak bernilai jika menghasilkan kesalahan order yang mahal.

# 17. Risks and Constraints

## 17.1. Technical Risks

- Integrasi ERP yang beragam.
- Kualitas katalog produk yang buruk.
- SKU matching yang ambigu.
- Data stok yang tidak real-time.
- API yang tidak stabil.
- Webhook delivery yang tidak konsisten.
- Duplicate transaction.
- Attachment extraction errors.

## 17.2. Business Risks

- Volume order calon pelanggan tidak cukup tinggi.
- Perusahaan sudah menggunakan solusi serupa.
- Proses order sangat berbeda antarindustri.
- Biaya integrasi lebih besar daripada nilai yang diberikan.
- Pelanggan tidak bersedia memberikan akses data.

## 17.3. Platform Constraints

WhatsApp Business Platform memiliki aturan pengiriman pesan, template, jendela layanan, permission, dan mekanisme onboarding tersendiri.

OrderDesk harus mematuhi kebijakan Meta dan memperhitungkan biaya komunikasi dalam model bisnisnya.

## 17.4. Operational Risks

- Agent salah memahami instruksi pelanggan.
- Agent memberikan informasi yang tidak sesuai sumber.
- Staf terlalu mempercayai rekomendasi AI.
- Pelanggan mengubah pesanan setelah transaksi dibuat.
- Sistem eksternal mengalami gangguan.

Mitigasi dilakukan melalui validasi backend, bounded autonomy, approval policy, monitoring, dan audit log.

# 18. Development Roadmap

## Phase 1: Product Foundation

- Finalisasi product scope.
- Menentukan target customer segment.
- Mendefinisikan order data model.
- Menyusun business rules.
- Membuat sample product catalog.
- Membuat workflow specification.

## Phase 2: Core Order Engine

- Customer identification.
- Message interpretation.
- Product matching.
- Unit conversion.
- Price calculation.
- Inventory validation.
- Order draft management.

## Phase 3: Conversational Agent

- WhatsApp integration.
- Webhook processing.
- Clarification workflow.
- Quotation generation.
- Customer confirmation.

## Phase 4: Transaction Execution

- Sales order creation.
- Idempotency.
- Error handling.
- Order status monitoring.
- Audit logging.

## Phase 5: Dashboard and Operations

- Order overview.
- Conversation monitoring.
- Approval queue.
- Exception management.
- Automation configuration.

## Phase 6: Pilot Validation

- Uji coba dengan satu bisnis.
- Bandingkan proses manual dan otomatis.
- Ukur processing time.
- Ukur error rate.
- Evaluasi kualitas product matching.
- Evaluasi biaya integrasi.
- Kumpulkan feedback pengguna.

# 19. Assumptions Requiring Validation

Dokumen ini masih merupakan product concept. Beberapa asumsi belum boleh dianggap sebagai fakta pasar.

1. Distributor target benar-benar memiliki masalah signifikan dalam pemrosesan order.
2. WhatsApp merupakan kanal order yang cukup dominan pada target customer.
3. Volume order cukup tinggi untuk membenarkan biaya otomatisasi.
4. Pelanggan memiliki katalog dan price list yang dapat diakses.
5. Data stok dapat diperoleh secara konsisten.
6. Perusahaan bersedia memberikan akses integrasi.
7. OrderDesk dapat mengurangi pekerjaan tanpa menambah beban administrasi baru.
8. Akurasi product matching dapat mencapai tingkat yang layak untuk operasi nyata.
9. Perusahaan bersedia membayar biaya setup dan subscription.
10. OrderDesk memiliki keunggulan yang cukup jelas dibanding chatbot dan sistem B2B ordering yang sudah tersedia.

Validasi harus dilakukan sebelum pengembangan produk penuh.

# 20. Product Principles

Prinsip berikut menjadi pedoman pengembangan OrderDesk.

**1. Existing Workflow First**

OrderDesk harus menyesuaikan diri dengan sistem operasional yang telah digunakan perusahaan.

**2. No Duplicate Data Entry**

Sistem tidak boleh menciptakan pekerjaan input berulang untuk data yang sudah tersedia.

**3. Source of Truth Matters**

AI tidak boleh menjadi sumber kebenaran untuk harga, stok, SKU, pembayaran, atau status transaksi.

**4. Autonomy With Boundaries**

Agent boleh bertindak mandiri hanya dalam batas kebijakan yang ditentukan.

**5. Every Action Is Traceable**

Setiap tindakan penting harus dapat ditelusuri.

**6. Exceptions Are First-Class**

Kondisi yang tidak dapat diselesaikan otomatis harus ditangani secara eksplisit, bukan disembunyikan.

**7. Reliability Over Flashiness**

Keakuratan transaksi dan penyelesaian workflow lebih penting daripada demonstrasi AI yang terlihat spektakuler.

**8. Business Value Over AI Complexity**

Teknologi AI digunakan untuk menyelesaikan pekerjaan bisnis, bukan sekadar menjadi fitur pemasaran.

# 21. Final Product Definition

OrderDesk adalah autonomous B2B order operations platform yang menghubungkan percakapan pelanggan dengan sistem operasional perusahaan.

Dengan memanfaatkan AI agent, deterministic business logic, durable workflow orchestration, dan integrasi sistem, OrderDesk mampu mengubah pesan pelanggan menjadi pesanan terstruktur, melakukan validasi, meminta klarifikasi, menghasilkan quotation, memproses persetujuan, dan membuat sales order melalui sistem yang sudah digunakan perusahaan.

Dalam pengembangan berikutnya, OrderDesk dapat berkembang menjadi platform pengelolaan siklus pesanan yang memantau pembayaran, fulfillment, pengiriman, dan pola pembelian pelanggan.

Tujuan akhirnya bukan menggantikan staf atau sistem perusahaan secara membabi buta, melainkan menghilangkan pekerjaan administratif berulang dan memungkinkan bisnis menangani lebih banyak pesanan dengan proses yang lebih konsisten.

---

## Reference Documentation

- Meta for Developers, WhatsApp Business Platform Overview: https://developers.facebook.com/documentation/business-messaging/whatsapp/overview
- Meta for Developers, WhatsApp Webhooks: https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-whatsapp/
- Meta for Developers, Message Templates: https://developers.facebook.com/docs/graph-api/reference/whats-app-business-account/message_templates/
- Meta for Developers, Interactive Message Templates: https://developers.facebook.com/docs/whatsapp/api/messages/message-templates/interactive-message-templates/

**Document Status:** Initial Product Concept. Market assumptions, pricing, integrations, and operational requirements require further validation before becoming implementation commitments.