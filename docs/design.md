# OrderDesk
## UI/UX Design Document
**Version:** 1.0  
**Status:** Initial Design Specification  
**Product:** OrderDesk  
**Platform:** Web Dashboard + WhatsApp Customer Interface

---

# 1. Design Overview

## 1.1 Product Experience

OrderDesk adalah platform operasional pemrosesan pesanan B2B yang menghubungkan percakapan pelanggan melalui WhatsApp dengan proses pengelolaan order distributor.

Pengalaman produk dibangun di sekitar dua antarmuka:

1. **Customer Interface:** WhatsApp sebagai tempat pelanggan mengirim pesanan, menerima konfirmasi, dan berkomunikasi dengan OrderDesk.
2. **Operations Dashboard:** Web dashboard sebagai tempat staf distributor memantau percakapan, memeriksa pesanan, menangani pengecualian, dan mengelola operasional.

Kedua antarmuka harus terasa sebagai satu sistem yang terhubung.

## 1.2 UX Design Goals

- Memungkinkan staf memahami kondisi seluruh order tanpa harus membuka setiap percakapan.
- Mempermudah staf memeriksa hasil interpretasi AI.
- Memisahkan pekerjaan yang sudah berjalan otomatis dari pekerjaan yang membutuhkan intervensi manusia.
- Meminimalkan input data manual.
- Memberikan transparansi mengenai tindakan yang dilakukan agent.
- Memastikan pelanggan selalu mendapatkan informasi yang jelas mengenai status pesanannya.

## 1.3 Primary User Roles

**Operator / Sales Staff**

Pengguna utama dashboard. Bertugas memantau order, memeriksa hasil pemrosesan, menangani masalah, dan melakukan approval.

**Sales Manager / Supervisor**

Memantau performa operasional, menangani keputusan yang membutuhkan otorisasi lebih tinggi, serta mengelola kebijakan otomatisasi.

**Customer**

Pelanggan distributor yang melakukan pemesanan melalui WhatsApp. Tidak perlu menggunakan dashboard OrderDesk.

---

# 2. Product Information Architecture

Struktur navigasi utama dashboard:

- Overview
- Live Orders
- Conversations
- Approval Queue
- Exceptions
- Customers
- Products
- Automation Policies
- Integrations
- Activity Logs
- Settings

Untuk MVP, prioritas pengembangan antarmuka adalah Overview, Live Orders, Conversations, Approval Queue, Exceptions, Customers, dan Products.

Menu lainnya dapat hadir dalam bentuk implementasi sederhana atau ditambahkan pada tahap berikutnya.

---

# 3. Core User Flows

## 3.1 Standard Order Processing

Alur ketika pelanggan mengirim pesanan yang informasinya lengkap dan seluruh validasi berhasil.

1. Pelanggan mengirim pesan WhatsApp.
2. OrderDesk menerima pesan.
3. Agent mengidentifikasi pelanggan.
4. Agent menginterpretasikan produk, kuantitas, dan satuan.
5. Sistem mencocokkan produk dengan katalog.
6. Backend memvalidasi harga, stok, dan aturan pemesanan.
7. OrderDesk mengirim ringkasan pesanan kepada pelanggan.
8. Pelanggan mengonfirmasi pesanan.
9. Sistem membuat Sales Order.
10. Order muncul sebagai order yang berhasil dibuat di dashboard.

**UX Principle:** Pelanggan tidak perlu mengetahui proses internal AI. Mereka hanya perlu mendapatkan pengalaman pemesanan yang jelas dan konsisten.

## 3.2 Ambiguous Product Flow

Alur ketika sistem tidak yakin produk mana yang dimaksud pelanggan.

1. Pelanggan mengirim pesanan.
2. Agent menemukan beberapa kemungkinan produk.
3. Sistem tidak langsung memilih salah satunya.
4. OrderDesk mengirim pertanyaan klarifikasi.
5. Pelanggan memilih produk yang benar.
6. Sistem memperbarui draft order.
7. Proses validasi dilanjutkan.

Contoh:

Pelanggan: "Pesan 5 dus Aqua."

Jika katalog memiliki beberapa varian atau ukuran yang berpotensi cocok, OrderDesk meminta pelanggan memilih produk yang dimaksud.

**UX Principle:** Jangan menyembunyikan ketidakpastian AI. Lebih baik bertanya daripada membuat order yang salah.

## 3.3 Insufficient Stock Flow

Alur ketika jumlah stok tidak mencukupi.

1. Pelanggan meminta 20 unit produk.
2. Sistem menemukan stok hanya 12 unit.
3. OrderDesk memberi tahu pelanggan.
4. Sistem menawarkan pilihan yang diizinkan, misalnya memesan 12 unit atau menunggu restock.
5. Pelanggan memilih tindakan.
6. Draft order diperbarui.
7. Proses dilanjutkan.

Sistem tidak boleh mengubah kuantitas pesanan secara diam-diam.

## 3.4 Human Intervention Flow

Alur ketika agent tidak memiliki kewenangan untuk melanjutkan proses.

1. Agent menemukan kondisi yang membutuhkan persetujuan manusia.
2. Workflow masuk ke status Human Required.
3. Item muncul pada Approval Queue atau Exceptions.
4. Operator membuka detail kasus.
5. Operator memeriksa percakapan, draft order, dan alasan eskalasi.
6. Operator menyetujui, menolak, mengubah draft, atau mengambil alih percakapan.
7. Workflow dilanjutkan sesuai keputusan operator.

**UX Principle:** Operator harus memahami mengapa sistem meminta bantuan sebelum mengambil keputusan.

---

# 4. Dashboard Design

## 4.1 Overview

Overview merupakan halaman pertama setelah pengguna login.

Tujuannya memberikan gambaran singkat tentang kondisi operasional saat ini.

### Main Components

**Summary Cards**
- Orders Received
- Orders Completed
- Awaiting Confirmation
- Requires Attention

**Live Order Activity**

Daftar aktivitas order terbaru, termasuk pelanggan, waktu, nilai order, dan status.

**Attention Required**

Menampilkan kasus yang membutuhkan tindakan manusia, seperti:
- Product ambiguity
- Insufficient stock
- Customer not identified
- Approval required
- Integration failure

**Automation Performance**

Metrik sederhana:
- Straight-through processing rate
- Human intervention rate
- Average order processing time
- Order processing success rate

### Layout Concept

Header berisi nama halaman, tanggal, dan informasi akun.

Bagian utama menampilkan summary cards, diikuti daftar aktivitas dan panel Attention Required.

Halaman ini harus membantu operator menjawab tiga pertanyaan:

1. Apa yang sedang terjadi?
2. Apakah ada masalah?
3. Pekerjaan mana yang perlu ditangani terlebih dahulu?

## 4.2 Live Orders

Halaman untuk memantau seluruh pesanan yang diproses OrderDesk.

### Main Components

Filter:
- All Orders
- Draft
- Awaiting Confirmation
- Confirmed
- Created
- Cancelled

Search:
- Order ID
- Customer name
- Product name

Order Table:

| Column | Description |
|---|---|
| Order ID | Unique order identifier |
| Customer | Customer name |
| Items | Number of products |
| Total | Order amount |
| Created At | Order creation time |
| Status | Current order status |
| Action | Open order detail |

### Order Detail

Ketika operator membuka sebuah order, tampilkan:

**Order Information**
- Order ID
- Customer
- Order date
- Current status

**Order Items**

| Product | Quantity | Unit Price | Subtotal |
|---|---:|---:|---:|
| Product A | 5 box | Rp100.000 | Rp500.000 |
| Product B | 2 pcs | Rp50.000 | Rp100.000 |

**Order Summary**
- Subtotal
- Discount
- Additional charges
- Grand total

**Conversation Reference**

Tautan menuju percakapan WhatsApp yang menghasilkan order tersebut.

**Activity Timeline**

Riwayat perubahan order, termasuk konfirmasi pelanggan, validasi, dan pembuatan Sales Order.

Operator dapat melihat detail, tetapi perubahan data harus mengikuti permission dan status workflow.

## 4.3 Conversations

Halaman untuk memantau interaksi WhatsApp antara pelanggan dan OrderDesk.

Halaman ini menggunakan pola layout tiga bagian.

**Left Panel: Conversation List**

Menampilkan daftar percakapan dengan:
- Customer name
- Last message
- Timestamp
- Unread indicator
- Conversation status

**Center Panel: Chat View**

Menampilkan riwayat percakapan dalam format chat.

Pesan pelanggan dan pesan OrderDesk harus memiliki tampilan yang berbeda.

Selain pesan, tampilkan system event seperti:
- Customer identified
- Product matched
- Stock validation completed
- Clarification requested
- Order confirmation received

**Right Panel: Order Context**

Menampilkan konteks order yang sedang dibahas:
- Customer information
- Current draft order
- Product items
- Validation results
- Workflow status

### Important Interactions

Operator dapat:
- Membuka percakapan.
- Melihat draft order yang sedang diproses.
- Melihat alasan agent meminta klarifikasi.
- Mengirim pesan secara manual.
- Mengambil alih percakapan jika diperlukan.
- Melanjutkan workflow setelah intervensi manusia.

Sistem harus membedakan pesan yang dikirim oleh AI dan pesan yang dikirim oleh operator.

## 4.4 Approval Queue

Halaman untuk menangani tindakan yang membutuhkan persetujuan manusia.

Setiap item harus menjelaskan:

- Customer
- Related order
- Approval type
- Reason
- Requested action
- Timestamp

Contoh approval cases:

- Special discount request
- Credit limit exceeded
- Price discrepancy
- Unverified customer
- Manual product substitution

### Approval Detail

Ketika operator membuka sebuah approval:

1. Tampilkan alasan permintaan approval.
2. Tampilkan informasi pelanggan.
3. Tampilkan draft order terkait.
4. Tampilkan kebijakan yang menyebabkan approval diperlukan.
5. Berikan pilihan tindakan yang diizinkan.

Actions:
- Approve
- Reject
- Edit Draft
- Escalate

Setiap keputusan harus tercatat dalam Activity Logs.

## 4.5 Exceptions

Halaman untuk menangani workflow yang tidak dapat dilanjutkan secara normal.

Contoh:
- Product not found
- Customer not identified
- Missing product information
- Inventory unavailable
- WhatsApp delivery failure
- Integration error

Setiap exception harus memiliki:
- Exception type
- Related customer/order
- Description
- Timestamp
- Current workflow status
- Suggested resolution
- Available actions

Penting untuk membedakan Approval Queue dan Exceptions.

Approval Queue berisi keputusan yang menunggu otorisasi. Exceptions berisi masalah atau kondisi yang menghambat proses.

## 4.6 Customers

Halaman pengelolaan data pelanggan.

Informasi utama:
- Customer name
- WhatsApp number
- Customer code
- Price list
- Credit terms
- Credit limit
- Customer status

Customer detail juga menampilkan riwayat order dan percakapan.

Untuk MVP, pengelolaan pelanggan cukup mendukung pencarian, penambahan, pengubahan, dan impor data.

## 4.7 Products

Halaman pengelolaan katalog produk.

Informasi utama:
- SKU
- Product name
- Category
- Unit
- Price
- Stock
- Product aliases
- Conversion rules

Product detail memungkinkan operator memeriksa alias dan satuan alternatif yang digunakan agent ketika mencocokkan pesanan.

Katalog produk merupakan salah satu sumber data paling penting bagi akurasi OrderDesk.

---

# 5. WhatsApp Customer Experience

WhatsApp merupakan antarmuka utama pelanggan. Pengalaman harus sederhana, tidak terasa seperti sedang berbicara dengan form otomatis yang kaku.

## 5.1 Welcome and Identification

Ketika pelanggan mengirim pesan, OrderDesk mengidentifikasi nomor WhatsApp berdasarkan data pelanggan.

Jika pelanggan dikenali:

"Selamat siang, Pak Budi. Ada yang bisa kami bantu?"

Jika pelanggan tidak dikenali:

"Selamat siang. Sebelum memproses pesanan, boleh informasikan nama toko atau kode pelanggan Anda?"

Identifikasi pelanggan harus selesai sebelum sistem menggunakan harga atau ketentuan khusus pelanggan tersebut.

## 5.2 Order Interpretation

Contoh pesan pelanggan:

"Bang, kirim 5 dus Aqua 600 ml sama 3 dus Le Minerale."

OrderDesk menyusun draft order berdasarkan katalog.

Sistem tidak perlu memperlihatkan proses interpretasi internal. Namun, hasil pemahaman harus ditampilkan secara jelas agar pelanggan dapat memeriksa pesanannya.

## 5.3 Order Confirmation

Contoh format:

"Berikut ringkasan pesanan Anda:

1. Aqua 600 ml, 5 dus
2. Le Minerale, 3 dus

Total: RpXXX.XXX

Apakah pesanan ini sudah benar?

[Konfirmasi] [Ubah Pesanan] [Batalkan]"

Pilihan interaktif dapat menggunakan WhatsApp interactive messages jika didukung oleh implementasi dan kebijakan platform.

## 5.4 Confirmation Result

Setelah pelanggan mengonfirmasi:

"Pesanan Anda berhasil dikonfirmasi.

Nomor Order: ORD-000123

Pesanan sedang diproses oleh tim kami. Kami akan menginformasikan pembaruan selanjutnya."

Pesan ini hanya boleh dikirim setelah sistem benar-benar berhasil membuat order sesuai tahap yang dikomunikasikan.

---

# 6. Visual Design Direction

## 6.1 Design Principles

**Clarity over decoration**

Informasi operasional harus mudah dipindai. Hindari elemen dekoratif yang tidak memiliki fungsi.

**Information density with hierarchy**

Dashboard harus mampu menampilkan banyak informasi tanpa terlihat berantakan. Gunakan whitespace, typography, grouping, dan alignment secara konsisten.

**Status must be visible**

Setiap order dan workflow harus memiliki status yang jelas.

**Actions must be contextual**

Tombol tindakan hanya muncul ketika tindakan tersebut relevan dan diizinkan.

**Human and AI must be distinguishable**

Operator harus selalu mengetahui apakah suatu tindakan dilakukan oleh agent atau manusia.

## 6.2 Visual Direction

UI dashboard dibangun menggunakan **HeroUI** (`@heroui/react` + Tailwind CSS) di atas Next.js + TypeScript.

Arah visual yang disarankan:

- Clean, modern B2B SaaS.
- Minimalist interface.
- Neutral background.
- Strong typography hierarchy.
- Subtle borders and shadows.
- Consistent spacing.
- Status colors digunakan secara fungsional, bukan dekoratif.
- Hindari gradient berlebihan dan glassmorphism.

## 6.3 Component Guidelines

**Status Badge**

Gunakan label yang konsisten untuk status order dan workflow.

**Data Table**

Prioritaskan keterbacaan, sorting, filtering, dan pencarian.

**Timeline**

Gunakan untuk menunjukkan riwayat workflow dan aktivitas order.

**Chat Bubble**

Bedakan pesan pelanggan, pesan agent, pesan operator, dan system event.

**Confirmation Dialog**

Gunakan untuk tindakan penting seperti membatalkan order, menolak approval, atau mengambil alih percakapan.

**Empty State**

Setiap halaman harus memiliki empty state yang informatif. Contohnya, ketika tidak ada approval yang menunggu, tampilkan pesan bahwa seluruh approval sudah ditangani.

---

# 7. UX States and Edge Cases

Desain tidak hanya mencakup kondisi ideal. Setiap halaman perlu menangani kondisi berikut:

| State | Expected Behavior |
|---|---|
| Loading | Tampilkan indikator pemuatan |
| Empty | Tampilkan penjelasan dan tindakan berikutnya |
| Error | Tampilkan penyebab yang dapat dipahami |
| Pending | Jelaskan proses yang masih berjalan |
| Blocked | Tampilkan alasan workflow terhenti |
| Human Required | Arahkan ke tindakan operator |
| Completed | Tampilkan hasil akhir dan riwayat |

Khusus untuk order processing, jangan pernah menampilkan status Completed hanya karena agent sudah selesai berbicara dengan pelanggan. Status tersebut harus berdasarkan keberhasilan tindakan di sistem.

---

# 8. MVP UI Scope

Prioritas desain dan implementasi antarmuka:

| Priority | Screen | Scope |
|---|---|---|
| P0 | Overview | Operational summary |
| P0 | Live Orders | Order list and detail |
| P0 | Conversations | Chat and order context |
| P0 | Approval Queue | Review and approval |
| P0 | Exceptions | Error and exception handling |
| P1 | Customers | Customer management |
| P1 | Products | Product catalog |
| P2 | Automation Policies | Automation configuration |
| P2 | Integrations | External system connections |
| P2 | Activity Logs | Detailed audit history |
| P2 | Settings | Account configuration |

P0 adalah antarmuka yang harus tersedia untuk demonstrasi MVP. P1 mendukung pengelolaan data. P2 dapat dikembangkan setelah alur utama stabil.

---

# 9. Design Deliverables

Dokumen ini menjadi acuan untuk menghasilkan artefak desain berikutnya:

1. Information Architecture diagram.
2. User Flow diagram.
3. Low-fidelity wireframes.
4. High-fidelity UI design.
5. Reusable component library.
6. Interactive prototype.

Urutan pengerjaan dimulai dari user flow, kemudian wireframe, lalu visual design dan prototype.

---

# 10. Final Design Principle

OrderDesk harus memberikan dua pengalaman yang konsisten:

**For customers:** Pemesanan terasa mudah, jelas, dan dapat dipercaya.

**For operators:** Seluruh proses order dapat dipantau, dipahami, dan dikendalikan tanpa harus memeriksa setiap percakapan secara manual.

AI menangani pekerjaan yang dapat diotomatisasi. Manusia menangani keputusan yang membutuhkan penilaian atau otorisasi.

Tujuan akhirnya bukan membuat dashboard yang terlihat canggih karena memiliki AI, melainkan membuat operasional pemesanan menjadi lebih efisien, transparan, dan dapat diandalkan.