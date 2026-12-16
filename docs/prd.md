# ORDERDESK
## Product Requirements Document (PRD)

**Document Type:** Product Requirements Document  
**Version:** 1.0  
**Status:** Draft  
**Based on:** OrderDesk Product Concept v1.0  
**Product Category:** AI-powered B2B Order Operations  
**Working Name:** OrderDesk

---

# 1. Product Overview

## 1.1. Product Summary

OrderDesk adalah platform order operations yang membantu distributor B2B mengotomatisasi proses penerimaan dan pemrosesan pesanan pelanggan melalui WhatsApp.

Sistem menerima pesan pelanggan, mengidentifikasi pelanggan, memahami item yang dipesan, mencocokkan produk dengan katalog, memvalidasi harga dan stok, menangani klarifikasi, menghasilkan quotation, menerima konfirmasi, dan membuat sales order.

Proses tersebut dijalankan oleh AI agent yang bekerja bersama business logic engine dan workflow engine.

AI agent bertanggung jawab memahami permintaan dan menentukan langkah berikutnya. Sementara itu, seluruh keputusan transaksional seperti SKU, harga, kuantitas, stok, dan total pesanan harus divalidasi oleh backend berdasarkan data bisnis yang tersedia.

OrderDesk juga menyediakan dashboard bagi staf perusahaan untuk memantau pesanan, percakapan, persetujuan, dan pekerjaan yang mengalami kendala.

## 1.2. Core Product Workflow

Alur utama produk:

**WhatsApp Message → Customer Identification → Order Interpretation → Product Matching → Order Validation → Clarification (if needed) → Quotation → Customer Confirmation → Sales Order Creation**

Sebuah workflow dianggap berhasil apabila pesanan telah dibuat dan tersimpan sebagai sales order di sistem OrderDesk, dengan seluruh validasi dan persetujuan yang diwajibkan telah terpenuhi.

## 1.3. Product Goals

Tujuan MVP:

1. Mengurangi pekerjaan manual dalam mengubah pesan pelanggan menjadi data pesanan.
2. Mengotomatisasi identifikasi produk dan validasi informasi transaksi.
3. Memungkinkan AI agent menangani klarifikasi dan melanjutkan workflow setelah pelanggan membalas.
4. Menghasilkan quotation berdasarkan data bisnis yang valid.
5. Membuat sales order setelah memperoleh konfirmasi pelanggan.
6. Menyediakan visibilitas terhadap aktivitas agent dan status setiap pesanan.
7. Memastikan tindakan agent dapat dibatasi, diperiksa, dan ditelusuri.

## 1.4. Non-Goals

MVP tidak bertujuan untuk:

- Menggantikan ERP atau accounting software.
- Mengelola seluruh aktivitas CRM.
- Mengelola pembayaran pelanggan.
- Mengoptimalkan rute dan pengiriman.
- Mengelola supplier atau procurement.
- Menyediakan marketplace B2B.
- Menjalankan forecasting permintaan.
- Mengotomatisasi seluruh siklus bisnis perusahaan.
- Mendukung banyak kanal komunikasi sekaligus.
- Menjalankan transaksi tanpa batas persetujuan dan kebijakan.

---

# 2. Target Users and Actors

## 2.1. Primary Users

### Business Owner

Pemilik bisnis yang ingin meningkatkan kapasitas pemrosesan pesanan dan mengurangi pekerjaan administratif.

Kebutuhan:
- Melihat performa pemrosesan pesanan.
- Mengetahui jumlah order yang berhasil diotomatisasi.
- Mengawasi aktivitas agent.
- Mengatur batas kewenangan otomatisasi.

### Operations Manager

Manajer yang bertanggung jawab terhadap kelancaran operasional pemesanan.

Kebutuhan:
- Memantau seluruh pesanan.
- Menangani order bermasalah.
- Menyetujui tindakan tertentu.
- Memeriksa riwayat aktivitas.

### Order Administration Staff

Staf yang menangani pesanan pelanggan.

Kebutuhan:
- Melihat percakapan pelanggan.
- Memeriksa hasil interpretasi agent.
- Mengoreksi draft pesanan.
- Menangani klarifikasi yang tidak dapat diselesaikan agent.
- Memantau status pesanan.

## 2.2. External Actor

### B2B Customer

Pelanggan bisnis yang melakukan pemesanan melalui WhatsApp.

Kebutuhan:
- Mengirim pesanan dengan bahasa sehari-hari.
- Mendapatkan informasi produk dan harga yang akurat.
- Mendapatkan klarifikasi jika pesanan tidak jelas.
- Memeriksa ringkasan pesanan.
- Menyetujui atau mengubah pesanan.
- Mendapatkan konfirmasi bahwa pesanan berhasil dibuat.

## 2.3. System Actors

### AI Agent

Komponen yang memahami pesan, menentukan langkah berikutnya, menggunakan tools, dan mengelola interaksi dengan pelanggan.

### Workflow Engine

Komponen yang mengelola status, urutan pekerjaan, event, timeout, retry, dan kelanjutan workflow.

### Business Logic Engine

Komponen yang menjalankan validasi dan perhitungan berdasarkan aturan bisnis.

### Integration Adapter

Komponen yang menghubungkan OrderDesk dengan WhatsApp dan sumber data eksternal.

---

# 3. User Roles and Permissions

MVP menggunakan tiga role utama.

| Capability | Owner | Manager | Staff |
|---|---|---|---|
| View dashboard | Yes | Yes | Limited |
| View all orders | Yes | Yes | Yes |
| View conversations | Yes | Yes | Yes |
| Edit order draft | Yes | Yes | Yes |
| Approve restricted actions | Yes | Yes | Configurable |
| Manage automation policies | Yes | Limited | No |
| Manage product data | Yes | Yes | No |
| Manage customer data | Yes | Yes | No |
| Manage integrations | Yes | No | No |
| View audit logs | Yes | Yes | Limited |

Ketentuan:

1. Pengguna harus terautentikasi sebelum mengakses dashboard.
2. Setiap tindakan penting harus dikaitkan dengan identitas pengguna atau sistem.
3. Staff tidak boleh mengubah automation policies.
4. Hak persetujuan harus ditentukan melalui konfigurasi role.
5. Agent tidak memiliki hak akses langsung di luar tools yang disediakan.

---

# 4. Scope and Priorities

Prioritas fitur dibagi menjadi tiga kategori.

- **Must:** Wajib tersedia agar workflow inti dapat berjalan.
- **Should:** Penting, tetapi dapat ditunda jika menghambat penyelesaian MVP.
- **Could:** Fitur tambahan yang tidak menentukan keberhasilan workflow inti.

## 4.1. MVP Scope

| Feature | Priority |
|---|---|
| WhatsApp message intake | Must |
| Webhook processing | Must |
| Customer identification | Must |
| Text message interpretation | Must |
| Product catalog lookup | Must |
| Product alias matching | Must |
| SKU matching | Must |
| Unit normalization | Must |
| Price validation | Must |
| Inventory validation | Must |
| Order draft creation | Must |
| Clarification workflow | Must |
| Workflow persistence | Must |
| Quotation generation | Must |
| Customer confirmation | Must |
| Sales order creation | Must |
| Duplicate prevention | Must |
| Order dashboard | Must |
| Conversation history | Must |
| Basic human approval | Must |
| Activity and audit logs | Must |
| Voice note transcription | Should |
| Product image extraction | Could |
| CSV sales order export | Should |
| Advanced automation policies | Could |
| Multi-warehouse support | Could |
| Order analytics | Could |

## 4.2. MVP Environment

MVP pertama menggunakan satu perusahaan distributor fiktif.

Dataset awal:

- 100 produk.
- 20 pelanggan.
- Beberapa customer-specific price lists.
- Product aliases.
- Unit conversion rules.
- Inventory records.
- Beberapa contoh promosi.
- Beberapa kondisi pelanggan yang memerlukan approval.

MVP dapat menggunakan internal database sebagai sumber data bisnis dan penyimpanan sales order.

WhatsApp dapat dihubungkan melalui WhatsApp Business Platform. Jika integrasi aktual belum tersedia, sistem harus menyediakan adapter simulasi untuk pengujian workflow. Simulasi tidak boleh dianggap sebagai integrasi WhatsApp yang sudah berfungsi.

---

# 5. Functional Requirements

## 5.1. Authentication and User Management

**FR-AUTH-01: User Login**

Sistem harus menyediakan mekanisme login untuk pengguna dashboard.

Acceptance Criteria:
- Pengguna dapat login menggunakan kredensial yang valid.
- Login dengan kredensial salah ditolak.
- Pengguna yang belum login tidak dapat mengakses halaman internal.
- Session pengguna harus dapat diakhiri melalui logout.

**FR-AUTH-02: Role-Based Access Control**

Sistem harus membatasi fitur berdasarkan role pengguna.

Acceptance Criteria:
- Setiap pengguna memiliki satu role.
- Pengguna hanya dapat menjalankan tindakan yang diizinkan untuk rolenya.
- Akses yang tidak diizinkan ditolak oleh backend, bukan hanya disembunyikan di frontend.

## 5.2. Business Data Management

### Product Catalog

**FR-DATA-01: Product Import**

Sistem harus dapat mengimpor katalog produk melalui CSV.

Informasi minimum:

- SKU.
- Product name.
- Brand, jika tersedia.
- Description, jika tersedia.
- Base unit.
- Selling unit.
- Product status.

Acceptance Criteria:
- Sistem dapat membaca file CSV dengan format yang ditentukan.
- Sistem memvalidasi kolom wajib.
- SKU duplikat ditolak atau ditandai sebagai konflik.
- Baris yang tidak valid dilaporkan kepada pengguna.
- Data produk yang berhasil diimpor dapat digunakan dalam pencarian.

**FR-DATA-02: Product Alias**

Sistem harus mendukung beberapa nama alternatif untuk satu produk.

Contoh:

| SKU | Official Name | Alias |
|---|---|---|
| BR001 | Beras Premium 5 kg | beras premium, beras 5 kilo |
| MY002 | Minyak Goreng 1 L | minyak 1 liter, minyak kuning |
| GL003 | Gula Pasir 1 kg | gula putih, gula 1 kilo |

Acceptance Criteria:
- Satu SKU dapat memiliki beberapa alias.
- Alias dapat digunakan dalam product search.
- Alias yang terhubung ke beberapa SKU harus ditandai sebagai ambigu.
- Sistem tidak boleh otomatis memilih SKU ketika terdapat konflik yang belum terselesaikan.

**FR-DATA-03: Customer Import**

Sistem harus mendukung impor data pelanggan melalui CSV.

Informasi minimum:

- Customer ID.
- Customer name.
- WhatsApp number.
- Customer status.
- Default delivery address.

Acceptance Criteria:
- Nomor WhatsApp dapat digunakan untuk pencocokan pelanggan.
- Customer ID harus unik.
- Nomor telepon harus dinormalisasi ke format yang konsisten.
- Nomor yang terhubung ke lebih dari satu akun harus ditandai sebagai konflik.

**FR-DATA-04: Price List Management**

Sistem harus menyediakan data harga produk.

Informasi minimum:

- SKU.
- Customer ID atau customer group.
- Selling unit.
- Unit price.
- Effective date.
- Price status.

Acceptance Criteria:
- Sistem dapat mengambil harga berdasarkan pelanggan dan produk.
- Harga khusus pelanggan harus diprioritaskan sesuai aturan konfigurasi.
- Harga yang tidak aktif atau sudah kedaluwarsa tidak boleh digunakan.
- Jika harga tidak ditemukan, sistem tidak boleh mengarang harga.

**FR-DATA-05: Inventory Management**

Sistem harus menyediakan data stok untuk validasi pesanan.

Informasi minimum:

- SKU.
- Warehouse ID, jika digunakan.
- Available quantity.
- Inventory timestamp.

Acceptance Criteria:
- Sistem dapat memeriksa stok berdasarkan SKU.
- Sistem membedakan stok tersedia dan stok yang tidak dapat dijual jika data tersebut tersedia.
- Jika data stok tidak tersedia atau terlalu lama, sistem harus menandai hasil validasi sebagai tidak dapat dipastikan.
- Sistem tidak boleh menganggap stok tersedia hanya karena produk terdaftar.

**FR-DATA-06: Unit Conversion**

Sistem harus mendukung aturan konversi satuan.

Contoh:

- 1 dus = 12 botol.
- 1 karton = 24 unit.
- 1 sak = 25 kg.

Acceptance Criteria:
- Sistem hanya menggunakan aturan konversi yang telah dikonfigurasi.
- Konversi harus menghasilkan nilai yang konsisten.
- Sistem harus menolak konversi yang tidak tersedia.
- Sistem harus menyimpan satuan asli pelanggan dan satuan hasil normalisasi.

## 5.3. Message Intake

**FR-MSG-01: Receive WhatsApp Message**

Sistem harus menerima pesan masuk melalui WhatsApp Business Platform webhook.

Acceptance Criteria:
- Webhook dapat menerima event pesan masuk.
- Pesan disimpan sebelum diproses lebih lanjut.
- Setiap pesan memiliki external message ID.
- Pesan duplikat tidak boleh menghasilkan workflow baru.
- Pesan yang gagal diproses dapat dicoba kembali.

**FR-MSG-02: Supported Message Types**

MVP harus mendukung:
- Text message.
- Voice note, jika fitur transkripsi diaktifkan.

Acceptance Criteria:
- Pesan teks dapat diteruskan ke proses interpretasi.
- Voice note dapat diunduh melalui mekanisme resmi platform dan ditranskripsikan.
- Pesan dengan tipe yang belum didukung diberi status yang jelas.
- Kegagalan ekstraksi media tidak boleh dianggap sebagai pesan berhasil diproses.

**FR-MSG-03: Conversation Management**

Sistem harus mengelompokkan pesan berdasarkan pelanggan dan percakapan.

Acceptance Criteria:
- Pesan masuk dan keluar tersimpan.
- Setiap pesan memiliki timestamp dan arah komunikasi.
- Pesan dapat ditampilkan dalam urutan kronologis.
- Pesan dapat dihubungkan dengan order task yang relevan.

## 5.4. Customer Identification

**FR-CUST-01: Identify Customer**

Sistem harus mengidentifikasi pelanggan menggunakan nomor WhatsApp.

Acceptance Criteria:
- Nomor yang cocok dengan tepat satu customer account dapat diidentifikasi otomatis.
- Nomor yang tidak dikenal menghasilkan status `unknown_customer`.
- Nomor yang memiliki konflik menghasilkan status `customer_conflict`.
- Agent tidak boleh memproses transaksi untuk pelanggan yang belum teridentifikasi sesuai kebijakan.

**FR-CUST-02: Customer Context Retrieval**

Setelah pelanggan dikenali, sistem mengambil informasi yang diperlukan untuk pemrosesan order.

Data yang dapat diambil:
- Customer ID.
- Customer name.
- Customer status.
- Delivery address.
- Applicable price list.
- Credit status jika tersedia.
- Customer-specific rules jika tersedia.

Acceptance Criteria:
- Data yang digunakan harus berasal dari sumber yang tercatat.
- Informasi yang tidak tersedia ditandai sebagai unavailable.
- Sistem tidak boleh mengisi informasi pelanggan berdasarkan tebakan model.

## 5.5. Order Interpretation

**FR-ORD-01: Extract Order Intent**

Sistem harus menentukan apakah pesan pelanggan merupakan permintaan pemesanan.

Acceptance Criteria:
- Pesan yang berisi permintaan order dapat memulai order task.
- Pesan yang bukan permintaan order tidak boleh otomatis menghasilkan sales order.
- Pesan ambigu dapat diarahkan ke klarifikasi.

**FR-ORD-02: Extract Order Items**

Sistem harus mengekstrak item pesanan dari pesan pelanggan.

Informasi hasil ekstraksi:

- Mentioned product name.
- Quantity.
- Unit.
- Optional product attributes.
- Original message reference.

Acceptance Criteria:
- Sistem menghasilkan struktur data yang sesuai schema.
- Setiap item menyimpan referensi ke bagian pesan yang menjadi dasar interpretasi jika memungkinkan.
- Kuantitas dan satuan yang tidak dapat dipastikan harus ditandai.
- Item yang tidak dapat diekstrak tidak boleh diam-diam dihilangkan.

**FR-ORD-03: Product Matching**

Sistem harus mencocokkan hasil ekstraksi dengan katalog produk.

Urutan pencocokan yang dapat digunakan:
1. Exact SKU atau kode produk.
2. Exact official name.
3. Configured alias.
4. Fuzzy matching.
5. Semantic matching.

Acceptance Criteria:
- Hasil akhir harus merujuk pada SKU yang benar-benar tersedia di katalog.
- Sistem menyimpan kandidat dan alasan pencocokan.
- Jika terdapat beberapa kandidat yang tidak dapat dibedakan secara meyakinkan, sistem meminta klarifikasi.
- Confidence score tidak boleh menjadi satu-satunya dasar untuk melewati validasi bisnis.

**FR-ORD-04: Order Draft Creation**

Setelah item berhasil diekstrak, sistem membuat draft order.

Acceptance Criteria:
- Draft memiliki unique order task ID.
- Setiap item memiliki product reference, quantity, dan unit.
- Draft menyimpan status validasi setiap item.
- Draft dapat diperbarui tanpa membuat order task baru.
- Draft belum dianggap sebagai sales order.

## 5.6. Order Validation

**FR-VAL-01: Product Validation**

Setiap item harus diperiksa terhadap katalog resmi.

Acceptance Criteria:
- SKU harus terdaftar dan aktif.
- Produk yang tidak ditemukan tidak boleh masuk ke quotation sebagai produk valid.
- Produk yang tidak aktif ditandai sebagai tidak dapat dipesan.

**FR-VAL-02: Unit Validation**

Sistem harus memvalidasi satuan pesanan.

Acceptance Criteria:
- Satuan harus sesuai aturan produk.
- Konversi hanya dilakukan jika aturan tersedia.
- Kuantitas hasil konversi disimpan secara eksplisit.
- Satuan yang tidak dikenal memicu klarifikasi.

**FR-VAL-03: Price Validation**

Sistem harus mengambil harga resmi berdasarkan pelanggan dan produk.

Acceptance Criteria:
- Harga berasal dari price list yang berlaku.
- Harga harus memiliki referensi sumber.
- Jika harga tidak tersedia, item tidak dapat dinyatakan valid.
- Perubahan harga setelah quotation harus memicu validasi ulang.

**FR-VAL-04: Inventory Validation**

Sistem harus memeriksa ketersediaan stok.

Acceptance Criteria:
- Sistem membandingkan jumlah yang diminta dengan jumlah yang tersedia.
- Jika stok cukup, item dapat dilanjutkan.
- Jika stok tidak cukup, sistem menandai kekurangan.
- Sistem dapat menawarkan kuantitas yang tersedia berdasarkan data aktual.
- Sistem tidak boleh menawarkan substitusi produk tanpa aturan atau persetujuan pelanggan.

**FR-VAL-05: Order Calculation**

Backend harus menghitung nilai transaksi.

Acceptance Criteria:
- Subtotal dihitung berdasarkan harga dan kuantitas yang telah dinormalisasi.
- Diskon hanya diterapkan jika terdapat aturan yang valid.
- Pajak dan biaya lain hanya dihitung jika konfigurasi tersedia.
- Total harus dapat direproduksi dari data input yang sama.
- LLM tidak boleh menjadi komponen yang menghitung atau menentukan total final.

**FR-VAL-06: Validation Summary**

Sistem harus menghasilkan status validasi keseluruhan order.

Status konseptual:
- `valid`
- `requires_clarification`
- `partially_available`
- `invalid`
- `requires_human_review`
- `source_unavailable`

Acceptance Criteria:
- Setiap item memiliki hasil validasi sendiri.
- Order hanya dapat masuk ke tahap quotation jika seluruh item telah memenuhi persyaratan transaksi.
- Status `source_unavailable` tidak boleh diperlakukan sebagai valid.
- Sistem harus menyimpan alasan kegagalan validasi.

## 5.7. Clarification Workflow

**FR-CLAR-01: Generate Clarification**

Agent harus dapat meminta informasi tambahan ketika data tidak cukup untuk melanjutkan order.

Contoh:
- Produk memiliki beberapa kemungkinan SKU.
- Ukuran produk tidak disebutkan.
- Satuan tidak dikenal.
- Stok tidak mencukupi.
- Alamat pengiriman belum tersedia.

Acceptance Criteria:
- Pertanyaan harus merujuk pada masalah yang benar-benar ditemukan.
- Pertanyaan harus spesifik dan dapat dijawab pelanggan.
- Agent tidak boleh meminta informasi yang sudah tersedia dan valid.
- Workflow berpindah ke status menunggu pelanggan.

**FR-CLAR-02: Persist Order Context**

Sistem harus menyimpan draft dan konteks workflow ketika menunggu jawaban.

Acceptance Criteria:
- Draft order tetap tersimpan.
- Item yang sudah valid tidak perlu diekstrak ulang tanpa alasan.
- Pertanyaan yang belum terjawab tetap tercatat.
- Workflow dapat dilanjutkan setelah pesan baru diterima.

**FR-CLAR-03: Process Customer Reply**

Sistem harus menghubungkan balasan pelanggan dengan clarification yang masih aktif.

Acceptance Criteria:
- Balasan dapat dihubungkan ke workflow yang menunggu pelanggan.
- Agent dapat memperbarui draft berdasarkan jawaban.
- Perubahan yang memengaruhi harga, stok, SKU, atau kuantitas memicu validasi ulang.
- Jika balasan tidak dapat dipahami, agent meminta klarifikasi tambahan atau melakukan eskalasi.

**FR-CLAR-04: Clarification Timeout**

Sistem harus menangani workflow yang tidak memperoleh balasan.

Acceptance Criteria:
- Setiap workflow yang menunggu pelanggan dapat memiliki expiration deadline.
- Jika deadline tercapai, workflow ditandai `expired`.
- Draft tetap dapat dilihat oleh staf.
- Workflow yang kedaluwarsa tidak boleh otomatis membuat sales order.

## 5.8. Quotation and Confirmation

**FR-QUO-01: Generate Quotation**

Sistem harus menghasilkan ringkasan pesanan setelah validasi berhasil.

Informasi minimum:
- Customer.
- Product name.
- Quantity.
- Unit.
- Unit price.
- Subtotal.
- Discount jika berlaku.
- Total.
- Delivery information jika tersedia.

Acceptance Criteria:
- Semua nilai berasal dari data hasil validasi.
- Quotation memiliki unique quotation ID.
- Quotation menyimpan versi dan timestamp.
- Quotation dapat ditampilkan di dashboard dan dikirim kepada pelanggan.
- Quotation memiliki masa berlaku jika dikonfigurasi.

**FR-QUO-02: Send Quotation**

Agent harus dapat mengirim quotation melalui WhatsApp.

Acceptance Criteria:
- Pesan keluar tersimpan dalam conversation history.
- Status pengiriman dicatat.
- Kegagalan pengiriman tidak boleh dianggap sebagai quotation yang telah diterima pelanggan.
- Pengiriman harus mematuhi aturan platform WhatsApp yang berlaku.

**FR-QUO-03: Customer Confirmation**

Sistem harus meminta persetujuan eksplisit sebelum membuat sales order.

Acceptance Criteria:
- Pelanggan dapat menyetujui quotation.
- Pelanggan dapat menolak quotation.
- Pelanggan dapat meminta perubahan.
- Jawaban yang ambigu tidak dianggap sebagai persetujuan.
- Persetujuan harus dikaitkan dengan quotation version tertentu.
- Sales order tidak boleh dibuat sebelum persetujuan valid diterima.

**FR-QUO-04: Quotation Revision**

Jika pelanggan mengubah pesanan, sistem harus memperbarui draft dan menghasilkan quotation baru.

Acceptance Criteria:
- Perubahan tercatat dalam riwayat.
- Data yang terdampak divalidasi ulang.
- Quotation lama tidak boleh digunakan sebagai dasar transaksi baru.
- Persetujuan terhadap quotation lama tidak otomatis berlaku untuk versi baru.

## 5.9. Sales Order Creation

**FR-SO-01: Create Sales Order**

Sistem harus membuat sales order setelah seluruh syarat terpenuhi.

Preconditions:
- Customer teridentifikasi.
- Seluruh item valid.
- Harga valid.
- Stok telah diperiksa.
- Perhitungan selesai.
- Customer telah menyetujui quotation.
- Tidak ada approval internal yang masih tertunda.

Acceptance Criteria:
- Sales order memiliki unique order number.
- Sales order memiliki customer reference.
- Sales order menyimpan item dan nilai transaksi.
- Sales order menyimpan quotation reference.
- Sales order menyimpan confirmation reference.
- Sales order memiliki timestamp pembuatan.
- Sales order tidak dapat dibuat dua kali untuk satu transaksi yang sama.

**FR-SO-02: Idempotent Creation**

Sistem harus mencegah duplikasi transaksi akibat retry atau webhook berulang.

Acceptance Criteria:
- Setiap permintaan pembuatan order menggunakan idempotency key.
- Pengiriman ulang permintaan dengan key yang sama tidak membuat sales order baru.
- Sistem dapat memeriksa apakah transaksi sudah berhasil dibuat sebelum melakukan retry.
- Status transaksi harus dapat dibedakan antara berhasil, gagal, dan belum diketahui.

**FR-SO-03: Transaction Result**

Setelah sales order dibuat, sistem harus mengirimkan hasil kepada pelanggan.

Acceptance Criteria:
- Nomor order ditampilkan jika transaksi berhasil.
- Pesan sukses hanya dikirim setelah penyimpanan sales order terkonfirmasi.
- Jika transaksi gagal, pelanggan tidak boleh menerima pesan bahwa order berhasil.
- Jika status transaksi belum diketahui, sistem harus melakukan rekonsiliasi sebelum mencoba membuat ulang.

## 5.10. Human Approval

**FR-APR-01: Approval Queue**

Sistem harus menyediakan daftar tindakan yang memerlukan persetujuan manusia.

Contoh:
- Customer tidak terverifikasi.
- Konflik data pelanggan.
- Permintaan di luar kebijakan.
- Nilai transaksi melebihi batas.
- Perubahan khusus yang tidak dapat diproses otomatis.

Acceptance Criteria:
- Setiap approval request memiliki alasan.
- Approval request memiliki referensi workflow dan data terkait.
- Pengguna yang berwenang dapat menyetujui atau menolak.
- Keputusan tersimpan dalam audit log.
- Workflow dilanjutkan hanya setelah keputusan yang sesuai diterima.

**FR-APR-02: Approval Enforcement**

Backend harus memeriksa izin sebelum tindakan yang dibatasi dijalankan.

Acceptance Criteria:
- Agent tidak dapat melewati approval dengan mengirim tool call langsung.
- Pengguna tanpa permission tidak dapat menyetujui tindakan.
- Approval harus berlaku untuk tindakan dan data yang spesifik.
- Perubahan data setelah approval dapat membatalkan approval jika memengaruhi keputusan.

## 5.11. Dashboard and Monitoring

**FR-DASH-01: Overview Dashboard**

Sistem harus menampilkan ringkasan operasional.

Informasi minimum:
- Total order tasks.
- Orders awaiting customer.
- Orders awaiting approval.
- Orders completed.
- Orders requiring attention.

Acceptance Criteria:
- Angka ringkasan berasal dari data workflow aktual.
- Pengguna dapat membuka daftar detail dari setiap ringkasan.
- Data tidak boleh menampilkan transaksi yang belum benar-benar tersimpan sebagai completed order.

**FR-DASH-02: Order List**

Sistem harus menyediakan daftar order tasks.

Informasi minimum:
- Order task ID.
- Customer.
- Created time.
- Order value jika tersedia.
- Workflow status.
- Attention indicator.

Acceptance Criteria:
- Pengguna dapat membuka detail order.
- Pengguna dapat memfilter berdasarkan status.
- Pengguna dapat mencari berdasarkan customer atau order ID.
- Status harus sesuai dengan workflow state yang tersimpan.

**FR-DASH-03: Order Detail**

Halaman detail harus menampilkan:
- Customer information.
- Conversation history.
- Extracted order items.
- Product matching results.
- Validation results.
- Quotation versions.
- Confirmation records.
- Sales order reference.
- Workflow timeline.

Acceptance Criteria:
- Setiap perubahan penting dapat ditelusuri.
- Informasi draft dan sales order harus dibedakan secara visual.
- Pengguna dapat melihat alasan sebuah order memerlukan perhatian.

**FR-DASH-04: Conversation View**

Dashboard harus menampilkan komunikasi antara pelanggan dan agent.

Acceptance Criteria:
- Pesan masuk dan keluar ditampilkan secara kronologis.
- Pesan dapat dikaitkan dengan workflow.
- Status pengiriman pesan ditampilkan jika tersedia.
- Pengguna dapat melihat pesan yang menjadi dasar interpretasi order.

**FR-DASH-05: Exception Management**

Sistem harus menampilkan pekerjaan yang mengalami kendala.

Kategori:
- Customer conflict.
- Product ambiguity.
- Missing price.
- Insufficient stock.
- Integration failure.
- Approval required.
- Transaction failure.

Acceptance Criteria:
- Setiap exception memiliki kategori dan deskripsi.
- Exception memiliki referensi workflow.
- Pengguna dapat melihat tindakan yang diperlukan.
- Exception tidak boleh hilang hanya karena agent berhenti memproses.

## 5.12. Audit and Activity Logs

**FR-AUD-01: Record Agent Actions**

Sistem harus mencatat tindakan penting yang dilakukan agent.

Informasi minimum:
- Timestamp.
- Workflow ID.
- Agent action.
- Tool name.
- Tool input reference.
- Tool result reference.
- Execution status.

**FR-AUD-02: Record Human Actions**

Sistem harus mencatat tindakan pengguna dashboard.

Informasi minimum:
- User ID.
- Action.
- Timestamp.
- Affected entity.
- Previous value jika relevan.
- New value jika relevan.

**FR-AUD-03: Traceability**

Pengguna berwenang harus dapat menelusuri bagaimana suatu sales order dibuat.

Acceptance Criteria:
- Sales order dapat ditelusuri ke quotation.
- Quotation dapat ditelusuri ke draft order.
- Draft order dapat ditelusuri ke pesan pelanggan.
- Approval dapat ditelusuri ke pengguna yang menyetujuinya.
- Tool execution dapat ditelusuri ke workflow terkait.

---

# 6. Workflow Specification

Bagian ini mendefinisikan lifecycle utama sebuah order task.

## 6.1. Workflow States

| State | Description |
|---|---|
| `received` | Pesan diterima sistem |
| `identifying_customer` | Sistem mengidentifikasi pelanggan |
| `interpreting_order` | Agent mengekstrak permintaan |
| `matching_products` | Sistem mencocokkan produk |
| `validating_order` | Backend memvalidasi pesanan |
| `waiting_for_customer` | Menunggu klarifikasi atau persetujuan |
| `waiting_for_approval` | Menunggu persetujuan internal |
| `quotation_ready` | Quotation berhasil dibuat |
| `creating_sales_order` | Sales order sedang dibuat |
| `completed` | Sales order berhasil dibuat |
| `cancelled` | Pesanan dibatalkan |
| `expired` | Workflow kedaluwarsa |
| `blocked` | Workflow terhambat |
| `human_required` | Memerlukan penanganan manusia |
| `failed` | Workflow gagal secara permanen |

## 6.2. Main Workflow

```text
RECEIVED
   |
   v
IDENTIFY CUSTOMER
   |
   +---- Customer unknown/conflict
   |          |
   |          v
   |     HUMAN REQUIRED
   |
   v
INTERPRET ORDER
   |
   v
MATCH PRODUCTS
   |
   +---- Ambiguous product
   |          |
   |          v
   |    WAITING FOR CUSTOMER
   |          |
   |          v
   |    Resume workflow
   |
   v
VALIDATE ORDER
   |
   +---- Invalid or unavailable data
   |          |
   |          v
   |    Clarification / Human review
   |
   v
GENERATE QUOTATION
   |
   v
WAITING FOR CUSTOMER
   |
   +---- Customer rejects
   |          |
   |          v
   |       CANCELLED
   |
   +---- Customer requests changes
   |          |
   |          v
   |    Update draft and revalidate
   |
   +---- Customer approves
              |
              v
       Check internal approval
              |
              v
       CREATE SALES ORDER
              |
              +---- Failure / uncertain result
              |          |
              |          v
              |     Reconciliation
              |
              v
          COMPLETED
```

Diagram tersebut merupakan alur konseptual. Implementasi harus memperbolehkan workflow melompat ke status exception sesuai jenis kegagalan, tanpa kehilangan riwayat status sebelumnya.

## 6.3. State Transition Rules

1. Workflow hanya dapat berpindah melalui transisi yang diizinkan.
2. Setiap transisi harus menghasilkan event atau catatan status.
3. Workflow yang menunggu pelanggan harus dapat dilanjutkan oleh incoming message event.
4. Workflow yang menunggu approval harus dapat dilanjutkan oleh approval event.
5. Workflow yang completed tidak boleh kembali menjadi draft secara langsung.
6. Perubahan terhadap sales order yang sudah dibuat harus diperlakukan sebagai proses perubahan transaksi terpisah.
7. Retry tidak boleh menghasilkan transaksi duplikat.
8. Setiap workflow harus memiliki terminal state yang eksplisit.

## 6.4. Event Types

Event yang setidaknya perlu didukung:

- `message.received`
- `message.processed`
- `customer.identified`
- `customer.identification_failed`
- `order.interpreted`
- `product.matched`
- `validation.completed`
- `clarification.requested`
- `customer.replied`
- `quotation.created`
- `quotation.sent`
- `customer.confirmed`
- `customer.rejected`
- `approval.requested`
- `approval.granted`
- `approval.rejected`
- `sales_order.created`
- `sales_order.failed`
- `workflow.expired`
- `workflow.failed`

---

# 7. Data Requirements

Bagian ini mendefinisikan entitas konseptual yang dibutuhkan MVP. Struktur tabel dan implementasi database akan ditentukan pada tahap technical design.

## 7.1. Core Entities

### User
Mewakili pengguna dashboard.

Fields:
- id
- name
- email
- password hash atau authentication reference
- role
- status
- created_at

### Customer
Mewakili pelanggan bisnis.

Fields:
- id
- customer_code
- name
- whatsapp_number
- status
- default_delivery_address
- price_list_reference

### Product
Mewakili produk yang dapat dipesan.

Fields:
- id
- sku
- name
- brand
- description
- base_unit
- status

### ProductAlias
Mewakili nama alternatif produk.

Fields:
- id
- product_id
- alias
- normalized_alias

### UnitConversion
Mewakili aturan konversi satuan.

Fields:
- id
- product_id atau product_group_id
- source_unit
- target_unit
- conversion_factor
- status

### Price
Mewakili harga produk.

Fields:
- id
- product_id
- customer_id atau customer_group_id
- selling_unit
- unit_price
- effective_from
- effective_until
- status

### Inventory
Mewakili ketersediaan stok.

Fields:
- id
- product_id
- warehouse_id jika digunakan
- available_quantity
- unit
- updated_at

### Conversation
Mewakili percakapan dengan pelanggan.

Fields:
- id
- customer_id
- channel
- external_conversation_reference
- created_at
- updated_at

### Message
Mewakili pesan masuk atau keluar.

Fields:
- id
- conversation_id
- external_message_id
- direction
- message_type
- content_reference
- timestamp
- delivery_status

### OrderTask
Mewakili satu pekerjaan pemrosesan pesanan.

Fields:
- id
- customer_id
- conversation_id
- status
- current_step
- created_at
- updated_at
- expiration_at

### OrderDraft
Mewakili draft pesanan yang belum menjadi sales order.

Fields:
- id
- order_task_id
- version
- status
- subtotal
- discount
- total
- currency

### OrderItem
Mewakili item dalam draft atau sales order.

Fields:
- id
- order_reference
- product_id
- original_product_mention
- quantity
- original_unit
- normalized_quantity
- normalized_unit
- unit_price
- subtotal
- validation_status

### Quotation
Mewakili penawaran yang dikirim kepada pelanggan.

Fields:
- id
- order_draft_id
- version
- total
- status
- created_at
- expires_at

### CustomerConfirmation
Mewakili persetujuan atau penolakan pelanggan.

Fields:
- id
- quotation_id
- message_id
- decision
- timestamp

### SalesOrder
Mewakili transaksi yang telah dibuat.

Fields:
- id
- order_number
- customer_id
- quotation_id
- confirmation_id
- total
- status
- created_at

### Approval
Mewakili permintaan dan keputusan persetujuan internal.

Fields:
- id
- order_task_id
- requested_action
- reason
- status
- approver_id
- decision_timestamp

### WorkflowEvent
Mewakili perubahan status dan event workflow.

Fields:
- id
- order_task_id
- event_type
- payload_reference
- timestamp

### AuditLog
Mewakili catatan aktivitas sistem dan pengguna.

Fields:
- id
- actor_type
- actor_id
- action
- entity_type
- entity_id
- metadata_reference
- timestamp

## 7.2. Data Integrity Rules

1. SKU harus unik dalam satu katalog perusahaan.
2. Customer ID harus unik.
3. External message ID harus memiliki mekanisme deduplikasi.
4. Order task harus memiliki identitas unik.
5. Sales order harus memiliki order number unik.
6. Quotation harus memiliki version.
7. Confirmation harus mengacu pada quotation version tertentu.
8. Order item harus memiliki referensi produk yang valid sebelum transaksi dibuat.
9. Semua nilai transaksi harus berasal dari hasil perhitungan backend.
10. Data penting tidak boleh hilang ketika workflow berpindah status.

---

# 8. AI Agent Requirements

## 8.1. Agent Responsibilities

AI agent bertanggung jawab untuk:

- Memahami pesan pelanggan.
- Mengklasifikasikan intent.
- Mengekstrak item pesanan.
- Mengusulkan kandidat produk.
- Menentukan informasi yang belum tersedia.
- Menghasilkan pertanyaan klarifikasi.
- Memanggil tools yang diizinkan.
- Memahami hasil validasi.
- Menyusun respons pelanggan.
- Melanjutkan workflow berdasarkan event.

## 8.2. Agent Restrictions

AI agent tidak boleh:

1. Mengarang SKU atau produk.
2. Menentukan harga tanpa hasil lookup resmi.
3. Mengarang jumlah stok.
4. Menghitung total transaksi sebagai sumber final.
5. Menganggap pesan ambigu sebagai persetujuan.
6. Membuat sales order tanpa memenuhi preconditions.
7. Melewati approval internal.
8. Mengubah data master tanpa izin.
9. Mengklaim transaksi berhasil sebelum backend mengonfirmasi.
10. Menganggap tool call berhasil hanya karena telah dipanggil.

## 8.3. Tool Interface Requirements

Setiap tool harus memiliki:

- Nama dan deskripsi.
- Input schema.
- Output schema.
- Permission requirement.
- Error response.
- Timeout behavior.
- Audit record.

Tools minimum MVP:

| Tool | Responsibility |
|---|---|
| `get_customer` | Mengambil data pelanggan |
| `search_products` | Mencari produk |
| `get_product_details` | Mengambil detail SKU |
| `get_price` | Mengambil harga |
| `check_inventory` | Memeriksa stok |
| `convert_unit` | Mengonversi satuan |
| `calculate_order` | Menghitung nilai pesanan |
| `create_quotation` | Membuat quotation |
| `send_message` | Mengirim pesan |
| `update_order_draft` | Memperbarui draft |
| `create_sales_order` | Membuat sales order |
| `get_order_status` | Mengambil status transaksi |
| `escalate_task` | Mengarahkan pekerjaan ke manusia |

## 8.4. Structured Output

Hasil interpretasi agent harus mengikuti schema yang telah ditentukan.

Contoh konseptual:

```json
{
  "intent": "create_order",
  "items": [
    {
      "mentioned_name": "beras premium",
      "quantity": 5,
      "unit": "karung"
    },
    {
      "mentioned_name": "minyak",
      "quantity": 2,
      "unit": "dus"
    }
  ],
  "delivery_request": {
    "requested_date": "2026-12-07"
  },
  "requires_clarification": false
}
```

Output tersebut belum merupakan order valid. Backend tetap harus melakukan product matching dan validasi.

## 8.5. Agent Execution Model

Agent tidak boleh menjadi pemilik state workflow.

Workflow engine menyimpan state dan menentukan kapan agent dijalankan.

Pola eksekusi:

1. Workflow engine menerima event.
2. Workflow engine mengambil state terbaru.
3. Agent menerima konteks yang relevan.
4. Agent menentukan langkah berikutnya atau tool yang dibutuhkan.
5. Backend memvalidasi permission dan input.
6. Tool dieksekusi.
7. Hasil tool disimpan.
8. Workflow engine memperbarui state.
9. Proses berlanjut atau menunggu event baru.

Jika agent gagal, workflow harus tetap dapat dipulihkan dari state yang tersimpan.

---

# 9. Exception and Error Handling

## 9.1. Business Exceptions

| Condition | Expected Behavior |
|---|---|
| Unknown customer | Request verification or human review |
| Ambiguous product | Ask clarification |
| Product unavailable | Inform customer and offer valid alternatives |
| Insufficient stock | Show available quantity |
| Missing price | Block affected item and escalate |
| Unknown unit | Ask clarification |
| Invalid customer status | Block order |
| Customer rejects quotation | Cancel workflow |
| Customer changes order | Update draft and revalidate |

## 9.2. Technical Exceptions

| Condition | Expected Behavior |
|---|---|
| Webhook duplicate | Ignore duplicate event |
| Webhook processing failure | Retry safely |
| AI provider unavailable | Preserve task and retry or escalate |
| Inventory source unavailable | Mark validation as unavailable |
| WhatsApp delivery failure | Record failure and apply retry policy |
| Database unavailable | Do not claim successful transaction |
| Sales order timeout | Reconcile transaction before retry |
| Invalid tool output | Reject result and log error |

## 9.3. Failure Principles

- Tidak boleh mengubah kegagalan menjadi keberhasilan palsu.
- Tidak boleh menghilangkan order task yang gagal.
- Tidak boleh mengulangi tindakan transaksi tanpa pemeriksaan.
- Semua exception harus dapat dilihat oleh staf.
- Retry harus memiliki batas dan kebijakan.
- Workflow yang membutuhkan keputusan manusia harus tetap dapat diakses melalui dashboard.

---

# 10. Non-Functional Requirements

## 10.1. Reliability

- Sistem harus menjaga konsistensi state workflow.
- Pesan duplikat tidak boleh menghasilkan transaksi ganda.
- Kegagalan komponen AI tidak boleh menghapus data pesanan.
- Sistem harus mendukung retry untuk operasi yang aman diulang.
- Transaksi harus memiliki mekanisme idempotency.

## 10.2. Performance

Target awal MVP:

| Operation | Target |
|---|---|
| Dashboard initial load | ≤ 3 seconds under demo load |
| Customer lookup | ≤ 1 second under demo load |
| Product search | ≤ 2 seconds under demo load |
| Deterministic validation | ≤ 2 seconds under demo load |
| Order detail retrieval | ≤ 2 seconds under demo load |

Waktu pemrosesan AI dan pengiriman pesan bergantung pada provider eksternal. Target tersebut merupakan sasaran pengujian awal, bukan jaminan performa produksi.

## 10.3. Security

- Password harus disimpan dalam bentuk hash yang aman.
- API credentials dan token harus disimpan secara aman.
- Endpoint webhook harus memvalidasi keaslian request sesuai mekanisme platform.
- Akses dashboard harus menggunakan authentication dan authorization.
- Data pelanggan tidak boleh dapat diakses oleh pengguna tanpa izin.
- Input eksternal harus divalidasi.
- Aktivitas sensitif harus dicatat.

## 10.4. Data Privacy

- Sistem hanya menyimpan data yang dibutuhkan untuk pemrosesan order.
- Data pesan dan dokumen harus memiliki kebijakan retensi.
- Akses terhadap percakapan harus dibatasi berdasarkan role.
- Data sensitif tidak boleh dikirim ke model AI tanpa kebutuhan dan kontrol yang jelas.
- Penghapusan atau ekspor data harus mempertimbangkan kewajiban bisnis dan regulasi yang berlaku.

## 10.5. Observability

Sistem harus menyediakan:
- Application logs.
- Workflow logs.
- Tool execution logs.
- Integration status.
- Error tracking.
- Audit trail.

Setiap error penting harus dapat dikaitkan dengan workflow ID.

## 10.6. Maintainability

- Business logic harus dipisahkan dari AI orchestration.
- Integrasi eksternal harus menggunakan adapter.
- Workflow state harus dikelola secara eksplisit.
- Tool interface harus memiliki schema yang konsisten.
- Perubahan aturan bisnis tidak boleh mengharuskan perubahan prompt untuk setiap kasus.

---

# 11. User Experience Requirements

## 11.1. Dashboard Information Architecture

Struktur navigasi MVP:

1. Overview
2. Orders
3. Conversations
4. Approval Queue
5. Exceptions
6. Products
7. Customers
8. Settings
9. Activity Logs

## 11.2. Order List

Setiap baris order setidaknya menampilkan:

- Order ID.
- Customer name.
- Created time.
- Total value jika tersedia.
- Current status.
- Attention indicator.

Pengguna dapat:
- Mencari order.
- Memfilter status.
- Mengurutkan berdasarkan waktu.
- Membuka detail order.

## 11.3. Order Detail

Halaman detail menjadi pusat pengawasan workflow.

Informasi yang harus tersedia:

**Customer Information**

Identitas pelanggan dan informasi pengiriman.

**Conversation**

Riwayat pesan pelanggan dan agent.

**Order Items**

Daftar item, kuantitas, satuan, SKU, dan harga.

**Validation**

Hasil validasi setiap item dan alasan jika gagal.

**Quotation**

Versi quotation yang pernah dibuat.

**Workflow Timeline**

Urutan event dan perubahan status.

**Actions**

Tindakan yang boleh dilakukan pengguna berdasarkan role dan status workflow.

## 11.4. Interface Principles

- Status order harus mudah dibedakan.
- Draft harus dibedakan dari sales order.
- Informasi yang memerlukan perhatian harus terlihat jelas.
- Hasil AI harus dapat diperiksa sebelum tindakan penting.
- Jangan menampilkan confidence score tanpa konteks yang dapat dipahami.
- Setiap tindakan pengguna harus memberikan feedback yang jelas.

---

# 12. Acceptance Criteria for MVP

MVP dinyatakan memenuhi kebutuhan inti apabila seluruh skenario berikut berhasil.

## Scenario A: Normal Order

Input:

"Bang, kirim beras premium 5 karung dan minyak goreng 2 dus."

Expected Result:

1. Pesan diterima dan disimpan.
2. Customer berhasil diidentifikasi.
3. Agent mengekstrak dua item.
4. Kedua item dicocokkan dengan SKU yang benar.
5. Sistem memvalidasi satuan, harga, dan stok.
6. Backend menghitung total.
7. Quotation dibuat.
8. Quotation dikirim kepada pelanggan.
9. Pelanggan memberikan persetujuan eksplisit.
10. Sales order dibuat satu kali.
11. Nomor order dikirim kepada pelanggan.
12. Dashboard menampilkan status completed.

## Scenario B: Ambiguous Product

Input:

"Bang, pesan minyak 2 dus."

Kondisi katalog:
- Minyak Goreng 1 L.
- Minyak Goreng 2 L.

Expected Result:

1. Agent menemukan lebih dari satu kandidat.
2. Sistem tidak memilih SKU secara sembarangan.
3. Agent meminta klarifikasi.
4. Workflow masuk ke `waiting_for_customer`.
5. Draft tersimpan.
6. Pelanggan memilih salah satu produk.
7. Workflow dilanjutkan.
8. Produk divalidasi.
9. Quotation dibuat setelah validasi selesai.

## Scenario C: Insufficient Stock

Input:

"Pesan gula 10 sak."

Kondisi stok:
- Stok tersedia 6 sak.

Expected Result:

1. Produk berhasil diidentifikasi.
2. Sistem menemukan stok tidak mencukupi.
3. Agent memberi informasi bahwa stok tersedia 6 sak.
4. Pelanggan dapat menerima jumlah yang tersedia atau membatalkan item.
5. Sistem memperbarui draft.
6. Validasi ulang dilakukan.
7. Quotation dibuat berdasarkan jumlah yang disetujui.

## Scenario D: Customer Changes Order

Input awal:

"Pesan beras 5 karung."

Setelah quotation dikirim:

"Ubah jadi 8 karung."

Expected Result:

1. Agent mengidentifikasi perubahan kuantitas.
2. Draft diperbarui.
3. Stok dan harga divalidasi ulang.
4. Quotation versi baru dibuat.
5. Quotation sebelumnya tidak dapat digunakan untuk membuat sales order.
6. Persetujuan baru harus diterima.

## Scenario E: Duplicate Message

Kondisi:
Webhook mengirim event pesan yang sama lebih dari satu kali.

Expected Result:

1. Sistem mengenali external message ID yang sama.
2. Event duplikat tidak membuat order task baru.
3. Tidak ada quotation atau sales order duplikat.
4. Aktivitas duplikasi dapat ditelusuri melalui log.

## Scenario F: Sales Order Creation Timeout

Kondisi:
Permintaan pembuatan sales order mengalami timeout dan hasilnya belum diketahui.

Expected Result:

1. Workflow tidak langsung menandai transaksi gagal.
2. Sistem memeriksa apakah sales order sudah tersimpan.
3. Jika sudah tersimpan, workflow dilanjutkan sebagai completed.
4. Jika belum tersimpan, retry dilakukan dengan idempotency key yang sama.
5. Tidak boleh ada sales order ganda.

## Scenario G: Customer Not Recognized

Input:
Pesan berasal dari nomor yang tidak terdaftar.

Expected Result:

1. Sistem tidak mengasumsikan identitas pelanggan.
2. Workflow masuk ke status yang membutuhkan verifikasi.
3. Agent meminta informasi yang diperlukan atau mengarahkan ke staf.
4. Sales order tidak dapat dibuat sebelum identitas pelanggan valid.

---

# 13. MVP Success Metrics

Keberhasilan MVP dievaluasi menggunakan metrik berikut.

| Metric | Measurement |
|---|---|
| Order Interpretation Accuracy | Ketepatan ekstraksi item, kuantitas, dan satuan |
| SKU Matching Accuracy | Ketepatan SKU hasil pencocokan |
| Price Accuracy | Kesesuaian harga dengan sumber resmi |
| Quantity Accuracy | Kesesuaian kuantitas hasil interpretasi |
| Straight-Through Processing Rate | Persentase workflow yang selesai tanpa intervensi manusia |
| Human Intervention Rate | Persentase workflow yang memerlukan intervensi |
| Duplicate Order Rate | Jumlah transaksi duplikat |
| Order Processing Time | Waktu dari pesan masuk sampai sales order dibuat |
| Workflow Completion Rate | Persentase workflow yang mencapai terminal state |
| Integration Success Rate | Persentase operasi integrasi yang berhasil |

## 13.1. Initial Evaluation Targets

Target berikut merupakan sasaran pengujian internal, bukan klaim performa produk.

- SKU matching accuracy minimal 95% pada dataset pengujian yang representatif.
- Quantity extraction accuracy minimal 95%.
- Price accuracy 100% untuk transaksi yang berhasil dibuat.
- Tidak ada sales order duplikat dalam pengujian idempotency.
- Tidak ada sales order yang dibuat tanpa persetujuan yang diwajibkan.
- Seluruh workflow yang gagal dapat ditemukan dan ditelusuri.
- Setiap transaksi yang berhasil dapat ditelusuri ke pesan, quotation, dan confirmation terkait.

**Catatan:** Target akurasi perlu diukur menggunakan test set terpisah dari data yang digunakan untuk konfigurasi alias atau pengembangan sistem. Akurasi rata-rata tidak boleh menyembunyikan kesalahan pada kategori produk tertentu.

---

# 14. Dependencies

MVP bergantung pada beberapa komponen eksternal dan internal.

## 14.1. External Dependencies

- WhatsApp Business Platform untuk komunikasi aktual.
- AI model provider untuk interpretasi bahasa.
- Speech-to-text provider jika voice note didukung.
- Database untuk penyimpanan data.
- Hosting atau deployment environment.

## 14.2. Internal Dependencies

- Product catalog.
- Customer master.
- Price list.
- Inventory data.
- Unit conversion configuration.
- Workflow engine.
- Business logic engine.
- Dashboard application.

Jika suatu sumber data belum tersedia, MVP dapat menggunakan data simulasi. Namun, status simulasi harus terlihat jelas dan tidak boleh disamarkan sebagai data real-time.

---

# 15. Assumptions and Constraints

PRD ini dibuat berdasarkan asumsi berikut:

1. MVP hanya melayani satu perusahaan.
2. MVP menggunakan satu nomor WhatsApp.
3. Satu pelanggan diidentifikasi melalui satu nomor WhatsApp utama.
4. Katalog produk tersedia dalam format terstruktur.
5. Data harga dan stok tersedia di internal database MVP.
6. Sales order pertama dibuat dalam database OrderDesk, bukan ERP eksternal.
7. Pelanggan harus memberikan persetujuan eksplisit sebelum sales order dibuat.
8. Integrasi WhatsApp aktual dapat menggunakan akun dan konfigurasi yang memenuhi persyaratan Meta.
9. Satu order task merepresentasikan satu proses pemesanan.
10. Perubahan setelah sales order dibuat berada di luar workflow pembuatan order awal.

Asumsi tersebut perlu diperiksa sebelum tahap implementasi.

---

# 16. Out of Scope and Future Considerations

Fitur berikut tidak termasuk dalam MVP.

## 16.1. Payment Management

Pemantauan pembayaran, pencocokan invoice, dan status pelunasan.

## 16.2. Fulfillment and Delivery

Pemantauan proses packing, dispatch, pengiriman, dan bukti penerimaan barang.

## 16.3. Order Modification After Creation

Perubahan atau pembatalan sales order setelah transaksi dibuat.

## 16.4. External ERP Integration

Pembuatan sales order langsung ke ERP atau software akuntansi pihak ketiga.

## 16.5. Multi-Tenant Architecture

Dukungan untuk banyak perusahaan dengan konfigurasi dan isolasi data masing-masing.

## 16.6. Advanced Order Intelligence

Analisis pola pembelian, repeat order prediction, dan customer demand insights.

Fitur tersebut dapat dipertimbangkan setelah workflow inti terbukti andal.

---

# 17. Development Milestones

## Milestone 1: Foundation

Deliverables:
- Project structure.
- Database schema.
- Authentication.
- Role management.
- Product import.
- Customer import.
- Price and inventory dataset.
- Unit conversion configuration.

Definition of Done:
Pengguna dapat masuk ke dashboard dan mengelola data dasar yang dibutuhkan untuk pemrosesan order.

## Milestone 2: Order Processing Engine

Deliverables:
- Customer identification.
- Message interpretation interface.
- Product matching.
- Unit normalization.
- Price validation.
- Inventory validation.
- Order draft.
- Deterministic calculation.

Definition of Done:
Sistem dapat mengubah input pesan menjadi draft order dan memvalidasi item menggunakan dataset internal.

## Milestone 3: AI Agent and Workflow

Deliverables:
- Agent orchestration.
- Tool interface.
- Workflow state persistence.
- Clarification generation.
- Incoming reply handling.
- Workflow resumption.
- Exception handling.

Definition of Done:
Agent dapat memproses order, meminta klarifikasi, menunggu balasan, dan melanjutkan workflow tanpa kehilangan konteks.

## Milestone 4: Quotation and Transaction

Deliverables:
- Quotation generation.
- Quotation versioning.
- Customer confirmation.
- Approval mechanism.
- Sales order creation.
- Idempotency.
- Transaction reconciliation.

Definition of Done:
Sistem dapat membuat sales order setelah validasi dan persetujuan terpenuhi, tanpa menghasilkan transaksi ganda.

## Milestone 5: WhatsApp Integration

Deliverables:
- WhatsApp webhook.
- Incoming message handling.
- Outgoing message handling.
- Message status tracking.
- Media handling jika didukung.

Definition of Done:
Workflow dapat dijalankan melalui komunikasi WhatsApp aktual pada lingkungan pengujian.

## Milestone 6: Dashboard and Evaluation

Deliverables:
- Overview dashboard.
- Order list and detail.
- Conversation view.
- Approval queue.
- Exception management.
- Audit logs.
- Evaluation report.

Definition of Done:
Staf dapat mengawasi proses dari pesan masuk sampai sales order dibuat, serta menelusuri seluruh tindakan penting.

---

# 18. Open Decisions

Beberapa keputusan belum dapat ditetapkan hanya berdasarkan Product Concept.

| Decision | Current Assumption | Needs Resolution |
|---|---|---|
| Initial business segment | B2B distributor | Pilih satu jenis distributor untuk dataset dan validasi |
| WhatsApp integration | Official Business Platform | Tentukan akun dan metode integrasi |
| AI provider | Not fixed | Evaluasi kualitas, biaya, dan latency |
| Speech-to-text | Optional for MVP | Tentukan apakah voice note masuk prioritas awal |
| Inventory freshness | Internal dataset | Tentukan batas usia data yang dapat diterima |
| Quotation validity | Configurable | Tentukan default expiration |
| Customer confirmation | Explicit WhatsApp reply | Tentukan format konfirmasi yang tidak ambigu |
| Sales order destination | Internal database | Tentukan kapan integrasi eksternal diperlukan |
| Human approval | Basic approval | Tentukan tindakan yang wajib disetujui |
| Deployment | Not fixed | Tentukan lingkungan demo dan kebutuhan keamanan |

Keputusan yang belum terselesaikan tidak boleh diam-diam dianggap sebagai requirement final.

---

# 19. Definition of MVP Completion

MVP OrderDesk dinyatakan selesai apabila:

1. Sistem dapat menerima pesan pelanggan melalui WhatsApp atau adapter simulasi yang dinyatakan secara eksplisit.
2. Sistem dapat mengidentifikasi pelanggan berdasarkan data yang tersedia.
3. AI agent dapat mengekstrak permintaan pesanan ke struktur yang ditentukan.
4. Sistem dapat mencocokkan produk dengan katalog.
5. Backend dapat memvalidasi satuan, harga, dan stok.
6. Sistem dapat meminta klarifikasi dan melanjutkan workflow setelah menerima jawaban.
7. Sistem dapat menghasilkan quotation yang konsisten dengan hasil validasi.
8. Pelanggan dapat menyetujui atau menolak quotation.
9. Sistem hanya membuat sales order setelah seluruh preconditions terpenuhi.
10. Sistem mencegah pembuatan transaksi duplikat.
11. Dashboard dapat menampilkan status dan riwayat workflow.
12. Setiap tindakan penting dapat ditelusuri.
13. Kegagalan bisnis dan teknis dapat ditangani tanpa kehilangan data workflow.

---

# 20. Final Product Requirement

OrderDesk MVP harus membuktikan satu kemampuan utama:

**Mengubah pesan pelanggan B2B yang tidak terstruktur menjadi sales order yang tervalidasi melalui workflow yang dapat berjalan secara mandiri, menangani klarifikasi, dan tetap berada dalam batas kebijakan bisnis.**

Produk tidak dinilai dari seberapa banyak fitur AI yang dimiliki, melainkan dari kemampuannya menyelesaikan pekerjaan operasional secara benar, konsisten, dan dapat dipertanggungjawabkan.

PRD ini menjadi dasar untuk tahap berikutnya, yaitu technical design, system architecture, database design, API contract, dan implementation planning.

---

**Document Status:** Draft PRD v1.0

**Next Stage:** Technical Design and System Architecture

**Important Note:** Seluruh requirement dan target performa dalam dokumen ini merupakan spesifikasi awal MVP. Detail implementasi harus ditetapkan melalui technical design dan pengujian, sementara asumsi pasar harus divalidasi melalui calon pengguna sebelum dijadikan komitmen produk.