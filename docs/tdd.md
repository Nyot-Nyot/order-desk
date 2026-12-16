# ORDERDESK
## Technical Design Document (TDD)

**Document Type:** Technical Design Document  
**Version:** 1.0  
**Status:** Draft  
**Related Documents:** OrderDesk Product Concept v1.0, OrderDesk PRD v1.0  
**Product Category:** AI-powered B2B Order Operations  
**Architecture Approach:** Modular Monolith with Asynchronous Workflow Processing

---

# 1. Introduction

## 1.1. Purpose

Dokumen ini mendefinisikan rancangan teknis OrderDesk berdasarkan kebutuhan yang telah ditetapkan dalam Product Requirements Document (PRD).

TDD menjelaskan:

- Arsitektur sistem.
- Pembagian tanggung jawab komponen.
- Interaksi antarkomponen.
- Aliran data.
- Workflow orchestration.
- AI agent architecture.
- Business logic architecture.
- Database design.
- API design.
- Integration strategy.
- Reliability and error handling.
- Security.
- Testing strategy.
- Deployment architecture.
- Implementation structure.

Dokumen ini menjadi pedoman teknis sebelum implementasi dimulai.

## 1.2. Technical Objectives

Arsitektur OrderDesk harus memenuhi beberapa tujuan:

1. Memisahkan AI reasoning dari business transaction logic.
2. Menjamin workflow dapat dilanjutkan setelah proses terhenti.
3. Mencegah pembuatan sales order duplikat.
4. Memastikan setiap transaksi dapat ditelusuri ke sumber informasinya.
5. Memungkinkan integrasi dengan kanal komunikasi dan sistem eksternal.
6. Mempermudah pengujian setiap komponen secara independen.
7. Menjaga kompleksitas implementasi tetap sesuai dengan skala MVP.
8. Memungkinkan pengembangan menjadi sistem multi-tenant dan multi-integration di masa depan.

## 1.3. Design Principles

### Separation of Concerns

Setiap komponen harus memiliki tanggung jawab yang jelas.

AI Agent tidak bertanggung jawab menghitung transaksi. Workflow Engine tidak bertanggung jawab memahami bahasa pelanggan. Database tidak boleh menjadi tempat business rules tersebar secara acak.

### Backend as the Source of Truth

Seluruh keputusan transaksi harus divalidasi oleh backend berdasarkan data yang tersimpan atau diperoleh dari sumber resmi.

### Durable Execution

Workflow harus dapat dihentikan, disimpan, dan dilanjutkan tanpa kehilangan konteks.

### Controlled Autonomy

AI hanya boleh menjalankan tindakan melalui tools yang diizinkan.

### Explicit State Management

Status workflow harus direpresentasikan secara eksplisit dan tidak bergantung pada riwayat percakapan model.

### Idempotent Operations

Event dan permintaan yang diproses berulang tidak boleh menghasilkan transaksi duplikat.

### Modular Architecture

Komponen harus memiliki batas tanggung jawab yang jelas agar dapat dikembangkan dan diuji secara terpisah.

---

# 2. Architecture Overview

## 2.1. Architecture Style

OrderDesk menggunakan pendekatan **Modular Monolith**.

Seluruh modul utama berada dalam satu aplikasi backend, tetapi dipisahkan berdasarkan domain dan tanggung jawabnya.

Pemrosesan pesan, AI inference, dan workflow execution dapat dijalankan melalui background worker yang menggunakan codebase dan domain logic yang sama.

Pendekatan ini dipilih karena:

- MVP hanya melayani satu perusahaan.
- Jumlah workflow awal masih terbatas.
- Kompleksitas deployment perlu dijaga.
- Konsistensi transaksi lebih mudah dikelola dalam satu database.
- Batas modul dapat dipertahankan tanpa harus membangun microservices.

Arsitektur ini tidak mengharuskan seluruh proses berjalan secara synchronous.

Operasi yang membutuhkan waktu, seperti AI inference, media processing, dan pengiriman pesan, dijalankan secara asynchronous.

## 2.2. High-Level Architecture

```text
                  EXTERNAL WORLD
                         |
              +----------+----------+
              |                     |
        WhatsApp Platform       Dashboard User
              |                     |
              v                     v
       Webhook Receiver         Frontend App
              |                     |
              v                     v
       API / Application Layer
              |
     +--------+---------+
     |                  |
     v                  v
 Message Module     Dashboard API
     |
     v
 Event / Job Queue
     |
     v
 Workflow Engine
     |
     +---------------------------+
     |             |             |
     v             v             v
 AI Agent     Business Logic   Integration
 Orchestrator    Engine         Adapters
     |             |             |
     |             |             |
     +-------------+-------------+
                   |
                   v
             Database Layer
                   |
          +--------+--------+
          |        |        |
          v        v        v
       Orders   Customers  Products
          |
          v
       Audit Logs
```

Diagram tersebut menggambarkan batas tanggung jawab. Implementasi aktual dapat memiliki beberapa komponen yang berjalan dalam proses backend yang sama.

## 2.3. Main Architectural Layers

### Presentation Layer

Bertanggung jawab menyediakan antarmuka pengguna.

Komponen:
- Dashboard frontend.
- Order management interface.
- Conversation interface.
- Approval interface.
- Configuration interface.

### Application Layer

Bertanggung jawab menerima request dan mengoordinasikan use case.

Komponen:
- REST API.
- Authentication.
- Authorization.
- Request validation.
- Application services.

### Domain Layer

Berisi aturan dan konsep bisnis inti.

Komponen:
- Order domain.
- Product domain.
- Customer domain.
- Pricing domain.
- Inventory domain.
- Quotation domain.
- Approval domain.

### Workflow Layer

Mengatur lifecycle pekerjaan.

Komponen:
- Workflow state manager.
- Event dispatcher.
- Job scheduler.
- Retry manager.
- Timeout manager.
- Workflow resumption.

### AI Layer

Menangani interpretasi pesan dan pengambilan langkah berbasis konteks.

Komponen:
- Intent classifier.
- Order extractor.
- Product matching assistant.
- Clarification planner.
- Agent orchestrator.
- Response generator.

### Integration Layer

Menghubungkan sistem internal dengan layanan eksternal.

Komponen:
- WhatsApp adapter.
- AI model adapter.
- Speech-to-text adapter.
- External system adapters.

### Infrastructure Layer

Menyediakan kebutuhan teknis lintas modul.

Komponen:
- Database.
- Queue.
- Cache jika diperlukan.
- File storage.
- Logging.
- Monitoring.

---

# 3. Technology Stack Proposal

Stack berikut merupakan rekomendasi awal, bukan keputusan yang tidak dapat diubah.

Pemilihan teknologi akhir harus mempertimbangkan kemampuan implementasi, kebutuhan integrasi, dan kemudahan pengujian.

## 3.1. Proposed Stack

| Component | Proposed Technology | Responsibility |
|---|---|---|
| Frontend | Next.js + TypeScript + HeroUI | Dashboard UI |
| Backend | Python + FastAPI | API and application services |
| Database | Supabase (PostgreSQL) | Persistent application data |
| Data Access | SQLAlchemy / Supabase Client | Database and Supabase access |
| Migrations | Supabase SQL Migrations (`supabase/migrations/`) | Database schema versioning |
| Validation | Pydantic | Schema validation |
| Background Queue | Redis + Celery | Asynchronous jobs |
| Auth | Supabase Auth + Backend RBAC | Authentication & authorization |
| AI Integration | Provider abstraction | LLM access |
| Speech-to-Text | Provider abstraction | Voice transcription |
| File Storage | Supabase Storage | Media and attachments |
| API Documentation | OpenAPI | API contract |
| Containerization | Docker | Development and deployment |
| Testing | Pytest + frontend test tooling | Automated testing |

## 3.2. Backend Language

Python direkomendasikan untuk backend MVP karena:

- Ekosistem AI dan LLM cukup matang.
- Integrasi dengan speech-to-text dan document processing relatif mudah.
- FastAPI menyediakan asynchronous API dan schema validation.
- Pydantic mempermudah validasi input dan output terstruktur.
- Pengembangan workflow dan integrasi dapat dilakukan tanpa membangun banyak infrastructure sendiri.

Pilihan ini bukan berarti Python harus digunakan untuk semua komponen selamanya.

Jika nantinya terdapat kebutuhan komputasi khusus, komponen tersebut dapat dipisahkan berdasarkan hasil pengukuran performa.

## 3.3. Frontend

Next.js, TypeScript, dan HeroUI (`@heroui/react` + Tailwind CSS) digunakan untuk dashboard.

Alasan:
- Mendukung aplikasi dashboard berbasis web yang modular.
- HeroUI menyediakan komponen UI modern yang konsisten, aksesibel, dan cepat dikembangkan.
- TypeScript membantu menjaga konsistensi kontrak data frontend dan backend.
- Mudah dikembangkan secara modular.

Frontend tidak boleh menjalankan business transaction logic. Seluruh validasi penting tetap berada di backend.

## 3.4. Database, Auth, dan Storage (Supabase)

Supabase digunakan sebagai platform utama untuk PostgreSQL database, Authentication, dan File Storage.

Alasan:
- Menyediakan managed PostgreSQL dengan relational data model, constraint, foreign key, dan JSONB.
- Menyediakan Supabase Auth untuk manajemen user, session, dan JWT yang diverifikasi oleh backend FastAPI untuk RBAC.
- Menyediakan Supabase Storage untuk media dan attachment (misalnya voice note dan gambar/dokumen pesanan).
- Skema database dikelola melalui Supabase SQL migrations (`supabase/migrations/`) dan dapat diverifikasi melalui Supabase MCP.

## 3.5. Background Processing

Redis dan Celery dapat digunakan untuk asynchronous job processing.

Contoh pekerjaan:
- Processing incoming messages.
- AI inference.
- Voice transcription.
- Sending WhatsApp messages.
- Workflow continuation.
- Scheduled timeout checks.

Redis digunakan sebagai message broker, bukan sebagai penyimpanan permanen workflow.

State penting tetap disimpan di PostgreSQL.

## 3.6. Technology Decision Status

| Decision | Status |
|---|---|
| Modular monolith | Recommended |
| Supabase (PostgreSQL, Auth, Storage) | Selected |
| Supabase SQL Migrations (`supabase/migrations/`) | Selected |
| FastAPI | Recommended |
| Next.js + TypeScript + HeroUI | Selected |
| Redis + Celery | Recommended |
| AI provider | Selected (NVIDIA NIM via `AIProvider` adapter) |
| Speech-to-text provider | Undecided |
| Deployment provider | Undecided |

---

# 4. Component Design

## 4.1. API Gateway / Backend Application

Merupakan pintu masuk bagi dashboard dan external webhook.

Responsibilities:
- Menerima HTTP requests.
- Authentication.
- Authorization.
- Request validation.
- Routing ke application services.
- Response formatting.

API application tidak boleh menampung seluruh business logic secara langsung.

Controller hanya bertugas menerima request dan memanggil service yang relevan.

## 4.2. Message Module

Bertanggung jawab terhadap pesan yang masuk dan keluar.

Responsibilities:
- Menerima incoming message.
- Memvalidasi webhook event.
- Menyimpan message record.
- Mendeteksi duplicate message.
- Mengelola conversation reference.
- Mengirim outgoing message melalui adapter.
- Memperbarui delivery status.

Message Module tidak bertanggung jawab menentukan isi transaksi.

## 4.3. Customer Module

Responsibilities:
- Customer lookup.
- Customer identification.
- Customer status validation.
- Customer context retrieval.
- Customer reference management.

Customer identification menggunakan nomor WhatsApp yang telah dinormalisasi.

Jika terdapat lebih dari satu kemungkinan customer, proses harus menghasilkan conflict state.

## 4.4. Product Catalog Module

Responsibilities:
- Product lookup.
- SKU validation.
- Alias lookup.
- Product status validation.
- Unit information.
- Product search.

Modul ini menjadi sumber identitas produk yang valid.

AI dapat mengusulkan kandidat produk, tetapi hanya Product Catalog Module yang dapat mengembalikan SKU resmi.

## 4.5. Pricing Module

Responsibilities:
- Customer-specific price lookup.
- Price list selection.
- Effective date validation.
- Discount rule evaluation.
- Price calculation.

Harga tidak boleh ditentukan oleh model AI.

Setiap hasil harga harus memiliki source reference dan informasi masa berlakunya.

## 4.6. Inventory Module

Responsibilities:
- Stock lookup.
- Available quantity calculation.
- Inventory freshness checking.
- Stock availability validation.

Untuk MVP, inventory dapat menggunakan data internal.

Modul ini tidak boleh menganggap data stok valid jika timestamp-nya melewati batas freshness yang dikonfigurasi.

## 4.7. Order Module

Responsibilities:
- Create order draft.
- Update order draft.
- Manage order items.
- Calculate order totals.
- Manage quotation references.
- Create sales order.
- Maintain transaction status.

Order Module bertanggung jawab menjaga konsistensi transaksi.

## 4.8. AI Agent Module

Responsibilities:
- Intent interpretation.
- Order extraction.
- Product candidate suggestion.
- Clarification generation.
- Tool selection.
- Response generation.

AI Agent tidak memiliki akses langsung ke database.

Seluruh interaksi dengan data dan transaksi dilakukan melalui application tools.

## 4.9. Workflow Module

Responsibilities:
- Create workflow.
- Manage workflow state.
- Process events.
- Schedule jobs.
- Resume interrupted workflow.
- Handle timeout.
- Retry failed operations.
- Escalate exceptions.

Workflow Module merupakan pengendali utama proses pemesanan.

## 4.10. Approval Module

Responsibilities:
- Generate approval request.
- Validate approver permission.
- Record approval decision.
- Resume workflow after decision.
- Maintain approval history.

Approval harus terhubung dengan tindakan dan versi data yang disetujui.

## 4.11. Audit Module

Responsibilities:
- Record system actions.
- Record tool execution.
- Record user actions.
- Record workflow transitions.
- Maintain transaction traceability.

Audit log bersifat append-only pada level aplikasi. Perubahan atau penghapusan catatan audit tidak boleh tersedia melalui fungsi dashboard biasa.

---

# 5. Core Data Architecture

## 5.1. Database Design Principles

Database menggunakan relational model.

Setiap domain memiliki tabel utama yang jelas dan hubungan antartabel menggunakan foreign key.

Data fleksibel seperti event payload dan metadata dapat menggunakan JSONB jika memang dibutuhkan.

Prinsip desain:

1. Data transaksi harus konsisten.
2. Identitas eksternal harus dapat ditelusuri.
3. Draft order harus dibedakan dari sales order.
4. Perubahan quotation harus memiliki version history.
5. Workflow state harus tersimpan secara permanen.
6. Audit record tidak boleh bergantung pada conversation history.
7. Data hasil AI harus dibedakan dari data yang telah divalidasi.

## 5.2. Core Database Entities

### users

Menyimpan pengguna dashboard.

### roles

Menyimpan definisi role.

### customers

Menyimpan identitas pelanggan.

### products

Menyimpan katalog produk.

### product_aliases

Menyimpan nama alternatif produk.

### unit_conversions

Menyimpan aturan konversi satuan.

### price_lists

Menyimpan kelompok harga.

### product_prices

Menyimpan harga produk berdasarkan price list.

### inventory_records

Menyimpan ketersediaan stok.

### conversations

Menyimpan identitas percakapan.

### messages

Menyimpan pesan masuk dan keluar.

### order_tasks

Menyimpan workflow pemrosesan order.

### order_drafts

Menyimpan draft transaksi.

### order_items

Menyimpan item dalam draft.

### quotations

Menyimpan quotation dan versinya.

### customer_confirmations

Menyimpan keputusan pelanggan.

### sales_orders

Menyimpan transaksi yang berhasil dibuat.

### sales_order_items

Menyimpan detail item transaksi final.

### approvals

Menyimpan permintaan dan hasil persetujuan.

### workflow_events

Menyimpan event workflow.

### tool_executions

Menyimpan riwayat eksekusi tools.

### audit_logs

Menyimpan aktivitas sistem dan pengguna.

### integration_events

Menyimpan status event dari integrasi eksternal jika diperlukan.

## 5.3. Entity Relationship Overview

```text
CUSTOMERS
   |
   +---------- CONVERSATIONS
   |                |
   |                +---------- MESSAGES
   |
   +---------- ORDER_TASKS
                    |
                    +---------- ORDER_DRAFTS
                    |                |
                    |                +---------- ORDER_ITEMS
                    |                |                |
                    |                |                +---- PRODUCTS
                    |                |
                    |                +---------- QUOTATIONS
                    |                                  |
                    |                                  +---- CUSTOMER_CONFIRMATIONS
                    |                                  |
                    |                                  +---- SALES_ORDERS
                    |                                             |
                    |                                             +---- SALES_ORDER_ITEMS
                    |
                    +---------- APPROVALS
                    |
                    +---------- WORKFLOW_EVENTS
                    |
                    +---------- TOOL_EXECUTIONS

PRODUCTS
   |
   +---------- PRODUCT_ALIASES
   |
   +---------- PRODUCT_PRICES
   |
   +---------- INVENTORY_RECORDS
   |
   +---------- UNIT_CONVERSIONS
```

Diagram ini merupakan gambaran hubungan domain, bukan ERD final.

## 5.4. Important Database Constraints

Contoh constraint yang harus diterapkan:

- `products.sku` unique.
- `customers.customer_code` unique.
- `messages.external_message_id` unique untuk sumber dan konteks integrasi yang sesuai.
- `sales_orders.order_number` unique.
- `order_tasks.id` primary key.
- Foreign key untuk seluruh referensi transaksi.
- Positive quantity constraint untuk item order.
- Non-negative price constraint.
- Unique idempotency key untuk transaksi yang relevan.

Constraint harus ditegakkan di database jika memungkinkan, bukan hanya melalui frontend.

## 5.5. Order Draft and Sales Order Separation

Draft order dan sales order merupakan dua entitas berbeda.

Draft order:
- Masih dapat diubah.
- Belum merupakan transaksi final.
- Dapat memiliki beberapa versi quotation.
- Dapat dibatalkan tanpa mengubah transaksi final.

Sales order:
- Dibuat setelah persyaratan transaksi terpenuhi.
- Memiliki nomor transaksi.
- Memiliki referensi quotation yang disetujui.
- Tidak boleh diubah secara diam-diam melalui draft lama.

Pemisahan ini penting agar perubahan selama percakapan tidak merusak catatan transaksi yang sudah dibuat.

---

# 6. Order Processing Architecture

## 6.1. End-to-End Data Flow

Alur pemrosesan utama:

```text
1. Customer sends WhatsApp message
             |
             v
2. Webhook receives message
             |
             v
3. Validate and persist message
             |
             v
4. Publish message.received event
             |
             v
5. Workflow engine creates/resumes task
             |
             v
6. Identify customer
             |
             v
7. Extract order intent and items
             |
             v
8. Match products with catalog
             |
             v
9. Validate product, unit, price, stock
             |
             v
10. Check clarification requirements
             |
       +-----+-----+
       |           |
       v           v
   Clarify      Continue
       |           |
       v           v
 Wait for reply  Generate quotation
       |           |
       +----->-----+
                   |
                   v
           Send quotation
                   |
                   v
          Wait for confirmation
                   |
                   v
           Validate confirmation
                   |
                   v
           Check approval policy
                   |
                   v
           Create sales order
                   |
                   v
             Persist result
                   |
                   v
           Notify customer
                   |
                   v
               COMPLETED
```

## 6.2. Message Intake Sequence

1. WhatsApp mengirim webhook event.
2. Webhook receiver memvalidasi request.
3. Message Module memeriksa external message ID.
4. Jika event sudah pernah diproses, sistem menghentikan pemrosesan duplikat.
5. Jika event baru, pesan disimpan.
6. Sistem membuat job untuk memproses pesan.
7. Webhook mengembalikan HTTP response yang sesuai.
8. Background worker mengambil job.

Webhook handler harus ringan. AI inference tidak dijalankan langsung di dalam request webhook.

## 6.3. Customer Identification Sequence

1. Ambil nomor pengirim.
2. Normalisasi format nomor.
3. Cari customer berdasarkan nomor yang terdaftar.
4. Periksa jumlah hasil.
5. Jika tepat satu hasil aktif, lanjutkan.
6. Jika tidak ditemukan, hasilkan unknown customer.
7. Jika lebih dari satu hasil, hasilkan customer conflict.
8. Jika pelanggan tidak dapat diverifikasi, hentikan transaksi dan arahkan ke human review sesuai kebijakan.

## 6.4. Order Interpretation Sequence

1. Workflow engine mengambil pesan.
2. Agent menerima pesan dan konteks pelanggan.
3. Agent mengklasifikasikan intent.
4. Jika intent adalah order, agent mengekstrak item.
5. Output divalidasi menggunakan schema.
6. Product Catalog Module mencari kandidat SKU.
7. Backend menyimpan hasil pencocokan.
8. Item yang ambigu masuk ke clarification workflow.
9. Item yang valid diteruskan ke validation stage.

AI output tidak boleh langsung menjadi sales order item final tanpa validasi backend.

## 6.5. Validation Sequence

Untuk setiap item:

1. Validasi SKU.
2. Validasi product status.
3. Validasi selling unit.
4. Konversi unit jika diperlukan.
5. Ambil harga yang berlaku.
6. Ambil stok yang tersedia.
7. Bandingkan stok dengan jumlah yang diminta.
8. Hitung subtotal.
9. Simpan validation result.

Setelah semua item diproses, sistem menentukan status keseluruhan order.

## 6.6. Quotation and Confirmation Sequence

1. Backend menghasilkan quotation dari data tervalidasi.
2. Quotation disimpan dengan version number.
3. Agent menyusun pesan konfirmasi.
4. Message Module mengirim quotation.
5. Workflow berpindah ke waiting for customer.
6. Pelanggan mengirim keputusan.
7. Agent atau deterministic parser mengidentifikasi keputusan.
8. Backend memvalidasi keputusan terhadap quotation aktif.
9. Jika pelanggan menyetujui, workflow melanjutkan proses transaksi.
10. Jika pelanggan meminta perubahan, draft diperbarui dan divalidasi ulang.

## 6.7. Sales Order Creation Sequence

1. Workflow memeriksa seluruh preconditions.
2. Approval Module memeriksa kebutuhan persetujuan internal.
3. Order Module mempersiapkan transaksi.
4. Database transaction dimulai.
5. Idempotency key diperiksa.
6. Sales order dan sales order items dibuat.
7. Workflow event dicatat.
8. Database transaction di-commit.
9. Sistem menyimpan hasil transaksi.
10. Message Module mengirim nomor order kepada pelanggan.

Untuk MVP internal database, pembuatan sales order dan pencatatan event terkait harus dilakukan secara konsisten dalam satu transaksi database.

Jika pengiriman WhatsApp gagal setelah transaksi berhasil, sales order tidak boleh dibatalkan. Notifikasi dapat dicoba kembali secara terpisah.

---

# 7. Workflow Engine Design

## 7.1. Responsibility

Workflow Engine merupakan pengendali lifecycle order task.

Komponen ini bertanggung jawab atas:

- State transition.
- Event processing.
- Task scheduling.
- Retry.
- Timeout.
- Workflow resumption.
- Exception handling.

AI Agent tidak boleh menjadi pengendali state permanen.

## 7.2. Workflow State Model

State utama:

| State | Description |
|---|---|
| received | Pesan diterima |
| identifying_customer | Identifikasi pelanggan |
| interpreting_order | Interpretasi pesan |
| matching_products | Pencocokan produk |
| validating_order | Validasi transaksi |
| waiting_for_customer | Menunggu balasan pelanggan |
| waiting_for_approval | Menunggu persetujuan internal |
| quotation_ready | Quotation tersedia |
| creating_sales_order | Membuat sales order |
| completed | Transaksi berhasil dibuat |
| cancelled | Proses dibatalkan |
| expired | Workflow kedaluwarsa |
| blocked | Terhambat |
| human_required | Memerlukan manusia |
| failed | Gagal permanen |

## 7.3. State Transition Management

Setiap perubahan status harus melewati satu fungsi atau service yang bertanggung jawab memvalidasi transisi.

Contoh:

`validating_order → waiting_for_customer`

Diizinkan jika:
- Terdapat item yang membutuhkan klarifikasi.
- Pertanyaan klarifikasi telah dibuat.
- Draft telah tersimpan.

`waiting_for_customer → validating_order`

Diizinkan jika:
- Balasan pelanggan diterima.
- Balasan berhasil dihubungkan ke workflow.
- Informasi yang diperlukan telah diperoleh.

`creating_sales_order → completed`

Diizinkan jika:
- Sales order telah berhasil disimpan.
- Hasil transaksi telah dikonfirmasi oleh database.

Transisi yang tidak valid harus ditolak.

## 7.4. Durable Workflow

Workflow state harus disimpan dalam database.

Informasi minimum:

- Workflow ID.
- Current state.
- Current step.
- Customer ID.
- Conversation ID.
- Order draft ID.
- Last processed event ID.
- Retry count.
- Expiration timestamp.
- Created timestamp.
- Updated timestamp.

Workflow tidak boleh hanya disimpan dalam memory background worker.

Jika worker mati, proses harus dapat dilanjutkan oleh worker lain.

## 7.5. Event-Driven Execution

Workflow berjalan berdasarkan event.

Contoh:

`message.received`

Memulai atau melanjutkan pemrosesan pesan.

`customer.replied`

Melanjutkan workflow yang menunggu pelanggan.

`approval.granted`

Melanjutkan workflow yang menunggu persetujuan.

`workflow.expired`

Mengakhiri workflow yang melewati deadline.

Event harus disimpan sebelum atau bersamaan dengan proses yang menjadwalkan pekerjaannya agar tidak hilang ketika terjadi kegagalan.

## 7.6. Transactional Outbox

Untuk mencegah kehilangan event akibat ketidaksesuaian antara database dan message queue, MVP direkomendasikan menggunakan pola transactional outbox untuk event penting.

Contoh:

1. Database menyimpan pesan.
2. Database juga menyimpan outbox event dalam transaksi yang sama.
3. Background publisher membaca outbox.
4. Publisher mengirim event ke queue.
5. Event ditandai telah dipublikasikan.

Jika publisher gagal, event tetap tersimpan dan dapat dikirim ulang.

Consumer harus idempotent karena pengiriman ulang dapat terjadi.

## 7.7. Retry Policy

Retry hanya diterapkan untuk kegagalan yang berpotensi sementara.

Contoh:
- Network timeout.
- AI provider unavailable.
- Temporary database connection failure.
- WhatsApp API temporary error.

Retry tidak diterapkan secara otomatis untuk:
- Invalid customer.
- Invalid SKU.
- Missing price.
- Business rule violation.
- Explicit customer rejection.

Retry harus memiliki:
- Maximum attempt.
- Backoff interval.
- Error classification.
- Final failure state.
- Audit record.

## 7.8. Workflow Timeout

Setiap workflow yang menunggu pelanggan harus memiliki deadline.

Jika deadline tercapai:
- Workflow ditandai expired.
- Draft tetap disimpan.
- Tidak ada sales order yang dibuat.
- Dashboard menampilkan status expired.

Deadline tidak boleh menghapus data workflow.

---

# 8. AI Agent Architecture

## 8.1. Agent Design Philosophy

OrderDesk menggunakan tool-using AI agent dengan workflow orchestration eksternal.

Agent bertanggung jawab memahami informasi yang tidak terstruktur dan menentukan tindakan yang relevan.

Agent bukan database, bukan transaction engine, dan bukan workflow state manager.

## 8.2. Agent Execution Flow

```text
       WORKFLOW EVENT
              |
              v
       LOAD WORKFLOW STATE
              |
              v
       BUILD AGENT CONTEXT
              |
              v
       CALL AI MODEL
              |
              v
       RECEIVE STRUCTURED OUTPUT
              |
              v
       VALIDATE OUTPUT SCHEMA
              |
              v
       CHECK TOOL PERMISSION
              |
              v
       EXECUTE TOOL
              |
              v
       STORE TOOL RESULT
              |
              v
       UPDATE WORKFLOW STATE
              |
              v
       CONTINUE OR WAIT
```

## 8.3. Agent Responsibilities

Agent dapat:

- Mengidentifikasi intent pesan.
- Mengekstrak item order.
- Mengusulkan kandidat produk.
- Menentukan informasi yang perlu diklarifikasi.
- Memilih tool yang relevan.
- Menginterpretasikan hasil tool.
- Menyusun pesan kepada pelanggan.

## 8.4. Agent Restrictions

Agent tidak dapat:

- Mengakses database secara langsung.
- Mengubah harga master.
- Menentukan stok secara mandiri.
- Menghitung total final.
- Membuat sales order tanpa permission.
- Melewati approval.
- Mengubah workflow state tanpa validasi Workflow Module.
- Menandai transaksi berhasil tanpa hasil dari Order Module.

## 8.5. Tool Architecture

Tools harus berupa application-level functions dengan schema eksplisit.

Contoh:

### get_customer

Input:

```json
{
  "whatsapp_number": "+628123456789"
}
```

Output:

```json
{
  "status": "found",
  "customer": {
    "id": "CUS001",
    "name": "Toko Makmur",
    "status": "active"
  }
}
```

### search_products

Input:

```json
{
  "query": "beras premium",
  "customer_id": "CUS001"
}
```

Output:

```json
{
  "candidates": [
    {
      "sku": "BR001",
      "name": "Beras Premium 5 kg",
      "status": "active"
    }
  ]
}
```

### check_inventory

Input:

```json
{
  "sku": "BR001",
  "quantity": 5,
  "unit": "karung"
}
```

Output:

```json
{
  "sku": "BR001",
  "available_quantity": 8,
  "unit": "karung",
  "is_available": true,
  "updated_at": "2026-12-07T09:00:00+07:00"
}
```

### calculate_order

Input:

```json
{
  "customer_id": "CUS001",
  "items": [
    {
      "sku": "BR001",
      "quantity": 5,
      "unit": "karung"
    }
  ]
}
```

Output:

```json
{
  "subtotal": 500000,
  "discount": 0,
  "total": 500000,
  "currency": "IDR"
}
```

Contoh di atas hanya ilustrasi kontrak tool. Nilai dan schema final harus disesuaikan dengan model data implementasi.

## 8.6. Tool Permission Enforcement

Setiap tool harus memiliki kategori permission.

| Tool Category | Permission |
|---|---|
| Read customer | Read |
| Search products | Read |
| Read price | Read |
| Check inventory | Read |
| Calculate order | Read/Compute |
| Update draft | Write draft |
| Send message | External communication |
| Create quotation | Create quotation |
| Create sales order | Transaction write |
| Approve restricted action | Human authorization |

Permission diperiksa di backend sebelum tool dijalankan.

Prompt AI tidak dapat menggantikan authorization mechanism.

## 8.7. Structured Output Validation

Output AI harus divalidasi menggunakan schema.

Contoh order extraction:

```json
{
  "intent": "create_order",
  "items": [
    {
      "mentioned_name": "beras premium",
      "quantity": 5,
      "unit": "karung"
    }
  ],
  "delivery_request": null
}
```

Jika output tidak sesuai schema:
- Output ditolak.
- Agent dapat diminta memperbaiki output dengan batas retry.
- Jika tetap gagal, workflow masuk ke human review.

## 8.8. Context Management

Agent hanya menerima konteks yang dibutuhkan untuk langkah saat ini.

Konteks dapat terdiri dari:
- Current customer.
- Current conversation.
- Current order draft.
- Previous clarification.
- Relevant product candidates.
- Validation results.
- Allowed tools.
- Current workflow state.

Seluruh konteks diambil kembali dari database dan application services.

Conversation history tidak boleh menjadi satu-satunya tempat penyimpanan informasi transaksi.

## 8.9. Model Provider Abstraction

AI integration harus menggunakan adapter agar provider dapat diganti tanpa mengubah seluruh domain logic.

Contoh interface konseptual:

```python
class AIProvider:
    async def extract_order(self, message, context):
        ...

    async def classify_intent(self, message, context):
        ...

    async def generate_clarification(self, context):
        ...

    async def generate_response(self, context):
        ...
```

Implementasi aktual dapat menggunakan provider yang berbeda selama memenuhi kontrak yang sama.

---

# 9. Product Matching Architecture

## 9.1. Objective

Product matching bertujuan mengubah istilah produk yang digunakan pelanggan menjadi SKU resmi dalam katalog.

Product matching merupakan salah satu komponen kritis karena kesalahan identifikasi dapat menghasilkan transaksi yang salah.

## 9.2. Matching Pipeline

Tahapan pencocokan:

1. Normalize input text.
2. Exact SKU matching.
3. Exact product name matching.
4. Exact alias matching.
5. Fuzzy matching.
6. Semantic candidate retrieval jika diperlukan.
7. Candidate ranking.
8. Ambiguity evaluation.
9. Human or customer clarification.

## 9.3. Matching Strategy

### Exact Matching

Digunakan untuk kode produk dan nama yang cocok secara langsung.

### Alias Matching

Menggunakan alias yang telah dikonfigurasi perusahaan.

### Fuzzy Matching

Digunakan untuk menangani perbedaan penulisan sederhana.

### Semantic Matching

Digunakan untuk menemukan kandidat ketika pelanggan memakai istilah yang tidak persis sama dengan katalog.

Semantic matching hanya menghasilkan kandidat.

Hasilnya tetap harus diperiksa terhadap identitas dan atribut produk.

## 9.4. Ambiguity Handling

Contoh:

Input:
"Minyak 2 dus."

Katalog:
- Minyak Goreng 1 L.
- Minyak Goreng 2 L.
- Minyak Goreng Premium 1 L.

Jika informasi tidak cukup untuk menentukan SKU, sistem harus meminta klarifikasi.

Jangan memilih kandidat hanya karena memiliki similarity score tertinggi jika kandidat tersebut masih ambigu.

## 9.5. Evaluation

Product matching harus diuji menggunakan test set yang terpisah dari data konfigurasi.

Metrik:
- Top-1 accuracy.
- Top-k recall.
- Ambiguity detection accuracy.
- False positive rate.
- Human escalation rate.

False positive merupakan kesalahan penting karena sistem dapat terlihat berhasil padahal memilih produk yang salah.

---

# 10. Integration Architecture

## 10.1. Integration Adapter Pattern

Seluruh komunikasi dengan sistem eksternal harus melalui adapter.

Domain logic tidak boleh bergantung langsung pada SDK provider tertentu.

Contoh:

```text
Application Service
        |
        v
Integration Interface
        |
        v
Provider Adapter
        |
        v
External API
```

Keuntungan:
- Provider dapat diganti.
- Integration failure dapat diisolasi.
- Mock adapter dapat digunakan untuk testing.
- Domain logic tidak terikat pada protokol eksternal.

## 10.2. WhatsApp Integration

WhatsApp Business Platform digunakan untuk menerima dan mengirim pesan.

Komponen:
- Webhook endpoint.
- Webhook verification.
- Signature validation.
- Incoming message parser.
- Media retrieval.
- Outgoing message sender.
- Delivery status handler.

WhatsApp Adapter bertanggung jawab menerjemahkan event platform ke internal message format.

Domain layer tidak boleh menggunakan struktur payload WhatsApp secara langsung.

## 10.3. Internal Message Contract

Contoh internal message representation:

```json
{
  "external_id": "wamid.example",
  "channel": "whatsapp",
  "sender": "+628123456789",
  "message_type": "text",
  "content": {
    "text": "Pesan beras premium 5 karung"
  },
  "received_at": "2026-12-07T09:00:00+07:00"
}
```

Struktur ini merupakan representasi internal. Payload resmi platform harus dipetakan ke format tersebut oleh adapter.

## 10.4. WhatsApp Delivery Constraints

Implementasi harus mempertimbangkan:
- Webhook delivery behavior.
- Message template requirements.
- Customer service window.
- Messaging permissions.
- Media retrieval requirements.
- Rate limits.
- Platform pricing.

Aturan dan batas platform harus diverifikasi kembali melalui dokumentasi resmi Meta ketika implementasi dilakukan.

## 10.5. AI Provider Integration

AI Provider Adapter bertanggung jawab terhadap:
- Model request.
- Response parsing.
- Timeout.
- Retry.
- Token usage tracking.
- Error normalization.

AI provider failure tidak boleh menyebabkan workflow state hilang.

## 10.6. Future ERP Integration

ERP integration tidak menjadi syarat MVP.

Namun, Order Module harus menggunakan interface yang memungkinkan sales order dikirim ke sistem eksternal di masa depan.

Contoh konseptual:

```python
class SalesOrderGateway:
    async def create_sales_order(self, order):
        ...

    async def get_sales_order_status(self, external_id):
        ...
```

MVP dapat menggunakan internal database implementation.

Implementasi ERP di masa depan dapat mengganti adapter tanpa mengubah seluruh order workflow.

---

# 11. API Design

## 11.1. API Style

Backend menggunakan REST API dengan JSON.

Prefix:

`/api/v1`

API harus memiliki:
- Request validation.
- Consistent response format.
- Authentication.
- Authorization.
- Pagination untuk list endpoints.
- Error codes.
- API versioning.

## 11.2. Authentication Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login` | Login |
| POST | `/auth/logout` | Logout |
| GET | `/auth/me` | Current user |

## 11.3. Customer Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/customers` | List customers |
| GET | `/customers/{id}` | Customer detail |
| POST | `/customers/import` | Import customers |

## 11.4. Product Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/products` | List products |
| GET | `/products/{id}` | Product detail |
| POST | `/products/import` | Import products |
| GET | `/products/search` | Search products |
| POST | `/products/{id}/aliases` | Add product alias |

## 11.5. Order Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/orders` | List order tasks |
| GET | `/orders/{id}` | Order detail |
| GET | `/orders/{id}/timeline` | Workflow timeline |
| PATCH | `/orders/{id}/draft` | Update draft |
| POST | `/orders/{id}/cancel` | Cancel order task |

## 11.6. Quotation Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/quotations/{id}` | Quotation detail |
| POST | `/orders/{id}/quotation` | Generate quotation |
| POST | `/quotations/{id}/send` | Send quotation |

## 11.7. Approval Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/approvals` | List approvals |
| GET | `/approvals/{id}` | Approval detail |
| POST | `/approvals/{id}/approve` | Approve |
| POST | `/approvals/{id}/reject` | Reject |

## 11.8. Dashboard Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/dashboard/summary` | Operational summary |
| GET | `/dashboard/exceptions` | Exception list |
| GET | `/dashboard/activity` | Recent activity |

## 11.9. Webhook Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/webhooks/whatsapp` | Webhook verification |
| POST | `/webhooks/whatsapp` | Incoming events |

Webhook endpoints harus menggunakan mekanisme verifikasi dan validasi yang sesuai dengan platform.

## 11.10. API Response Format

Contoh successful response:

```json
{
  "success": true,
  "data": {
    "id": "ORD-TASK-001",
    "status": "waiting_for_customer"
  },
  "error": null
}
```

Contoh error response:

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order task was not found"
  }
}
```

Format tersebut merupakan konvensi internal API dan harus diterapkan secara konsisten.

---

# 12. Transaction Integrity and Reliability

## 12.1. Idempotency

Idempotency diperlukan untuk:
- Incoming webhook.
- Queue event processing.
- Sales order creation.
- Outgoing message jobs jika mekanisme provider mendukungnya.

Contoh key:

`create-sales-order:{order_task_id}:{quotation_version}`

Sistem harus memastikan bahwa permintaan dengan idempotency key yang sama tidak membuat transaksi baru.

## 12.2. Duplicate Detection

Duplicate detection dilakukan pada beberapa lapisan:

### Message Level

Menggunakan external message ID.

### Event Level

Menggunakan event ID atau unique event reference.

### Workflow Level

Memastikan satu event tidak diproses berulang tanpa kontrol.

### Transaction Level

Menggunakan idempotency key dan unique constraint.

## 12.3. Database Transactions

Operasi yang saling bergantung harus menggunakan database transaction.

Contoh pembuatan sales order:

```text
BEGIN TRANSACTION

1. Check idempotency key
2. Validate quotation reference
3. Validate customer confirmation
4. Insert sales order
5. Insert sales order items
6. Insert workflow event
7. Insert audit record
8. Insert outbox event

COMMIT
```

Jika salah satu operasi gagal, seluruh perubahan transaksi harus di-rollback.

## 12.4. External Side Effects

Pengiriman pesan WhatsApp tidak boleh dilakukan di tengah database transaction yang panjang.

Pola yang direkomendasikan:

1. Commit perubahan database.
2. Simpan outbox event.
3. Background worker mengambil event.
4. Worker mengirim pesan.
5. Worker menyimpan hasil pengiriman.

Dengan cara ini, kegagalan pengiriman pesan tidak membatalkan transaksi yang sudah berhasil.

## 12.5. Sales Order Timeout Reconciliation

Jika proses pembuatan sales order menghasilkan timeout:

1. Tandai hasil sebagai uncertain.
2. Jangan langsung mengulang transaksi.
3. Periksa idempotency record.
4. Cari sales order yang mungkin telah dibuat.
5. Jika ditemukan, tandai completed.
6. Jika tidak ditemukan, lakukan retry aman.
7. Jika hasil tetap tidak dapat dipastikan, eskalasi ke human review.

---

# 13. Security Architecture

## 13.1. Authentication

Dashboard harus menggunakan mekanisme autentikasi yang aman.

Session atau token harus memiliki expiration dan mekanisme invalidation.

## 13.2. Authorization

Role-Based Access Control digunakan untuk membatasi tindakan.

Authorization harus diperiksa di backend untuk setiap endpoint dan application service yang sensitif.

## 13.3. Secrets Management

Informasi berikut tidak boleh disimpan dalam source code:

- WhatsApp access token.
- App secret.
- AI provider API key.
- Database password.
- Storage credentials.
- Session secret.

Gunakan environment variables untuk development dan secret management yang sesuai untuk deployment.

## 13.4. Webhook Security

Webhook harus memvalidasi:
- Request signature jika disediakan platform.
- Verification token pada proses verifikasi.
- Request method.
- Payload structure.
- Event source.

Request yang tidak valid harus ditolak.

## 13.5. Prompt Injection Protection

Pesan pelanggan dianggap sebagai data tidak tepercaya.

Agent tidak boleh mengikuti instruksi di dalam pesan yang berusaha:
- Mengubah system instruction.
- Meminta akses database.
- Mengabaikan business rules.
- Mengubah permission.
- Memanggil tool yang tidak diizinkan.

Tool authorization harus dilakukan di backend dan tidak bergantung pada instruksi model.

## 13.6. Sensitive Data Handling

- Jangan mengirim data pelanggan yang tidak relevan ke AI provider.
- Batasi data yang dimasukkan ke prompt.
- Hindari menyimpan secret dalam log.
- Batasi akses terhadap file dan attachment.
- Terapkan kebijakan retensi data.

---

# 14. Observability and Monitoring

## 14.1. Logging

Log harus memiliki:
- Timestamp.
- Log level.
- Service/module.
- Workflow ID jika tersedia.
- Request ID.
- Error code.
- Relevant entity reference.

Jangan memasukkan access token, password, atau informasi sensitif secara langsung ke log.

## 14.2. Metrics

Metrik teknis:

- API response time.
- Webhook processing time.
- Queue depth.
- Queue processing latency.
- AI provider latency.
- AI provider error rate.
- Tool execution failure rate.
- Workflow completion time.
- Retry count.
- Database connection errors.

Metrik bisnis:

- Order tasks created.
- Completed sales orders.
- Human intervention rate.
- Product matching accuracy.
- Order processing time.
- Duplicate transaction count.

## 14.3. Workflow Traceability

Setiap aktivitas harus memiliki workflow ID yang konsisten.

Contoh:

```text
Workflow ID: WF-001

Message Received
Customer Identified
Order Interpreted
Products Matched
Validation Completed
Quotation Created
Quotation Sent
Customer Confirmed
Sales Order Created
Workflow Completed
```

Pengguna harus dapat menelusuri urutan tersebut melalui dashboard.

---

# 15. Testing Strategy

## 15.1. Unit Testing

Setiap modul harus memiliki unit tests.

Fokus:
- Unit conversion.
- Price calculation.
- Inventory validation.
- Product matching.
- State transition.
- Permission checking.
- Idempotency.
- Quotation calculation.

Business logic harus diuji tanpa memerlukan AI provider atau WhatsApp API.

## 15.2. Integration Testing

Pengujian interaksi antar modul.

Contoh:
- Customer Module dengan Order Module.
- Product Catalog dengan Pricing Module.
- Workflow Engine dengan AI Agent.
- Order Module dengan database.
- Message Module dengan WhatsApp adapter mock.

## 15.3. AI Evaluation Testing

AI harus diuji menggunakan dataset yang telah disiapkan.

Test cases:
- Nama produk resmi.
- Nama produk informal.
- Singkatan.
- Typo.
- Beberapa item dalam satu pesan.
- Kuantitas tidak jelas.
- Satuan tidak dikenal.
- Produk ambigu.
- Pesan bukan order.
- Instruksi yang mencoba memanipulasi agent.

Hasil AI harus dinilai berdasarkan ketepatan ekstraksi, kemampuan mendeteksi ambiguitas, dan kepatuhan terhadap batasan tool.

## 15.4. Workflow Testing

Workflow harus diuji dalam kondisi normal dan gagal.

Contoh:
- Customer membalas setelah beberapa jam.
- Worker mati ketika workflow berlangsung.
- Event diterima dua kali.
- AI provider gagal.
- WhatsApp delivery gagal.
- Database transaction rollback.
- Customer tidak merespons sampai timeout.
- Approval ditolak.
- Sales order creation timeout.

## 15.5. End-to-End Testing

Pengujian end-to-end mencakup:

1. Incoming WhatsApp message.
2. Customer identification.
3. Order interpretation.
4. Product matching.
5. Validation.
6. Clarification.
7. Quotation.
8. Confirmation.
9. Sales order creation.
10. Dashboard verification.

## 15.6. Testing Environments

### Unit Environment

Menggunakan mock dependencies.

### Integration Environment

Menggunakan database dan queue test.

### Staging Environment

Menggunakan konfigurasi integrasi eksternal yang aman untuk pengujian.

### Demo Environment

Menggunakan dataset distributor fiktif dan data transaksi demo.

---

# 16. Deployment Architecture

## 16.1. MVP Deployment

Untuk MVP, deployment dapat menggunakan satu environment yang menjalankan beberapa proses.

```text
                INTERNET
                   |
                   v
             REVERSE PROXY
                   |
          +--------+--------+
          |                 |
          v                 v
      FRONTEND           BACKEND API
                              |
                   +----------+----------+
                   |                     |
                   v                     v
              PostgreSQL              Redis
                                          |
                                          v
                                  BACKGROUND WORKER
                                          |
                             +------------+------------+
                             |            |            |
                             v            v            v
                           AI API     WhatsApp API   Storage
```

## 16.2. Container Services

Service yang dapat dijalankan melalui Docker Compose:

- frontend
- backend
- worker
- scheduler
- postgres
- redis
- object storage, jika diperlukan

Untuk MVP, frontend dan backend dapat berada dalam satu deployment environment.

Worker tetap dipisahkan sebagai process agar pekerjaan asynchronous tidak menghambat API.

## 16.3. Environment Configuration

Minimal environment:

- Development.
- Testing.
- Staging/Demo.

Setiap environment harus memiliki konfigurasi database, queue, credentials, dan external integrations masing-masing.

## 16.4. Backup and Recovery

- Database harus memiliki backup.
- File attachment harus memiliki kebijakan backup.
- Workflow yang belum selesai harus dapat dipulihkan.
- Worker dapat dijalankan ulang tanpa membuat transaksi duplikat.
- Recovery harus diuji, bukan hanya diasumsikan tersedia.

---

# 17. Proposed Backend Project Structure

Struktur direktori berikut direkomendasikan untuk menjaga pemisahan domain.

```text
orderdesk/
│
├── apps/
│   ├── api/
│   │   ├── main.py
│   │   ├── dependencies.py
│   │   └── routes/
│   │
│   ├── worker/
│   │   ├── main.py
│   │   └── tasks/
│   │
│   └── scheduler/
│       └── main.py
│
├── modules/
│   ├── auth/
│   ├── users/
│   ├── customers/
│   ├── products/
│   ├── pricing/
│   ├── inventory/
│   ├── messaging/
│   ├── conversations/
│   ├── orders/
│   ├── quotations/
│   ├── approvals/
│   ├── workflows/
│   ├── agent/
│   ├── integrations/
│   └── audit/
│
├── shared/
│   ├── database/
│   ├── queue/
│   ├── security/
│   ├── logging/
│   ├── exceptions/
│   └── schemas/
│
├── supabase/
│   └── migrations/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── workflow/
│   ├── agent/
│   └── e2e/
│
├── scripts/
│
├── docs/
│
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

Setiap module sebaiknya memiliki pembagian internal yang konsisten:

```text
orders/
├── domain/
│   ├── entities.py
│   ├── enums.py
│   └── rules.py
│
├── application/
│   ├── services.py
│   └── use_cases.py
│
├── infrastructure/
│   ├── models.py
│   └── repositories.py
│
└── api/
    ├── routes.py
    └── schemas.py
```

Tidak semua modul harus memiliki seluruh direktori tersebut jika memang belum diperlukan.

Tujuannya adalah menjaga agar domain logic tidak bercampur dengan HTTP handler, database query, atau provider SDK.

---

# 18. Implementation Constraints and Technical Risks

## 18.1. AI Dependency

Risiko:
- Provider mengalami gangguan.
- Output tidak konsisten.
- Model menghasilkan struktur yang tidak valid.
- Latency meningkat.
- Biaya inference bertambah.

Mitigasi:
- Provider abstraction.
- Structured output.
- Schema validation.
- Retry dengan batas.
- Human escalation.
- AI evaluation dataset.

## 18.2. Queue Reliability

Risiko:
- Job tertunda.
- Job diproses ulang.
- Worker berhenti.
- Event tidak terpublikasi.

Mitigasi:
- Durable state di PostgreSQL.
- Transactional outbox.
- Idempotent consumer.
- Retry policy.
- Dead-letter handling atau mekanisme failed-job storage.

## 18.3. Data Quality

Risiko:
- Alias salah.
- Harga tidak diperbarui.
- Stok kedaluwarsa.
- Unit conversion tidak akurat.

Mitigasi:
- Import validation.
- Source timestamp.
- Business constraints.
- Data conflict reporting.
- Human review.

## 18.4. Integration Complexity

Risiko:
- Perubahan API eksternal.
- Webhook gagal.
- Rate limit.
- Authentication expired.

Mitigasi:
- Adapter pattern.
- Integration health monitoring.
- Retry policy.
- Clear integration error state.

## 18.5. Architecture Complexity

Risiko:
- Abstraksi berlebihan.
- Terlalu banyak layer.
- Sulit menelusuri alur eksekusi.

Mitigasi:
- Modular monolith.
- Hindari microservices pada MVP.
- Hindari generic framework sebelum ada kebutuhan.
- Implementasikan satu workflow secara vertikal terlebih dahulu.

---

# 19. Technical Decisions and Open Questions

Keputusan berikut perlu dikunci sebelum atau selama implementasi awal.

| Decision | Recommendation | Status |
|---|---|---|
| Architecture | Modular monolith | Proposed |
| Backend | Python + FastAPI | Proposed |
| Frontend | Next.js + TypeScript + HeroUI | Selected |
| Database | Supabase (PostgreSQL) | Selected |
| Data Access & Migrations | SQLAlchemy / Supabase SQL (`supabase/migrations/`) | Selected |
| Queue | Redis + Celery | Proposed |
| Workflow state | Supabase PostgreSQL | Selected |
| Workflow execution | Custom state machine initially | Proposed |
| AI provider | NVIDIA NIM (`nvidia/nemotron-3.5-lightning-30b-a3b`) via adapter | Selected (MVP) |
| STT provider | Select after evaluation | Open |
| Storage | Supabase Storage | Selected |
| Authentication | Supabase Auth + Backend RBAC | Selected |
| WhatsApp integration | Official Business Platform | Required for real integration |
| ERP integration | Deferred | Out of MVP |

## 19.1. Custom Workflow Engine vs Workflow Framework

Untuk MVP, workflow dapat dimulai menggunakan state machine yang eksplisit di dalam aplikasi.

Namun, implementasi harus mempertimbangkan kebutuhan:
- Long-running workflows.
- Durable execution.
- Event correlation.
- Retry.
- Timeout.
- Human-in-the-loop.

Jika kompleksitas meningkat, workflow framework khusus dapat dievaluasi.

Jangan membangun workflow engine generik yang terlalu luas sebelum kebutuhan aktual terbukti.

## 19.2. Redis + Celery vs Dedicated Workflow Engine

Redis + Celery cukup untuk job processing MVP, tetapi bukan pengganti penuh dedicated durable workflow engine.

Celery menangani pekerjaan asynchronous. PostgreSQL tetap menyimpan state workflow.

Jika nantinya workflow semakin kompleks, teknologi seperti Temporal dapat dievaluasi sebagai alternatif orchestration.

Keputusan migrasi harus berdasarkan kebutuhan nyata, bukan sekadar menambah teknologi ke diagram arsitektur.

---

# 20. Recommended Implementation Order

Implementasi harus mengikuti vertical slice, bukan membangun semua modul sekaligus.

## Phase 1: Foundation

Build:
- Backend project setup.
- Database connection.
- Database migrations.
- Authentication.
- Customer model.
- Product model.
- Product import.
- Customer import.

Deliverable:

Sistem dapat menyimpan dan membaca data master.

## Phase 2: Deterministic Order Engine

Build:
- Product search.
- Alias matching.
- Unit conversion.
- Price lookup.
- Inventory lookup.
- Order draft.
- Order calculation.
- Validation results.

Deliverable:

Sistem dapat memproses input order terstruktur tanpa AI.

## Phase 3: AI Interpretation

Build:
- AI provider adapter.
- Intent classification.
- Order extraction.
- Structured output validation.
- Product matching assistance.
- Clarification generation.

Deliverable:

Sistem dapat mengubah pesan teks menjadi draft order yang tervalidasi.

## Phase 4: Durable Workflow

Build:
- Workflow state machine.
- Event handling.
- Queue integration.
- Retry.
- Timeout.
- Workflow resumption.
- Audit event.

Deliverable:

Order task dapat berlangsung lintas waktu dan dilanjutkan setelah menerima event baru.

## Phase 5: Transaction Lifecycle

Build:
- Quotation.
- Quotation versioning.
- Customer confirmation.
- Approval.
- Sales order creation.
- Idempotency.
- Transaction reconciliation.

Deliverable:

Sistem dapat menyelesaikan transaksi secara konsisten.

## Phase 6: Messaging Integration

Build:
- WhatsApp webhook.
- Incoming message adapter.
- Outgoing message adapter.
- Delivery status.
- Media processing jika diperlukan.

Deliverable:

Workflow dapat dijalankan melalui WhatsApp aktual.

## Phase 7: Dashboard

Build:
- Overview.
- Orders.
- Order detail.
- Conversations.
- Approval queue.
- Exceptions.
- Audit timeline.

Deliverable:

Pengguna dapat mengawasi seluruh workflow.

## Phase 8: Evaluation and Hardening

Build:
- AI evaluation.
- End-to-end tests.
- Failure simulation.
- Performance testing.
- Security review.
- Demo dataset.

Deliverable:

MVP siap didemonstrasikan dan dievaluasi.

---

# 21. Definition of Technical Completion

Technical implementation dianggap memenuhi rancangan ini apabila:

1. Backend memiliki pemisahan modul yang jelas.
2. Data master tersimpan secara konsisten.
3. Order processing tidak bergantung pada AI untuk perhitungan transaksi.
4. AI menghasilkan output terstruktur yang divalidasi.
5. Workflow state disimpan secara persisten.
6. Workflow dapat dilanjutkan setelah worker berhenti.
7. Event duplikat tidak menyebabkan transaksi duplikat.
8. Sales order hanya dibuat setelah seluruh preconditions terpenuhi.
9. Setiap tindakan penting memiliki audit record.
10. Integrasi eksternal menggunakan adapter.
11. Kegagalan eksternal tidak menghilangkan workflow.
12. Sistem memiliki automated tests untuk business logic dan workflow.
13. Seluruh skenario utama PRD dapat dijalankan melalui environment demo.

---

# 22. Final Technical Architecture Decision

OrderDesk MVP menggunakan arsitektur modular monolith dengan asynchronous background processing.

PostgreSQL menjadi penyimpanan utama untuk data bisnis, workflow state, dan transaksi. Redis dan Celery digunakan untuk menjalankan pekerjaan asynchronous. Backend mengelola business logic, application services, dan workflow orchestration.

AI Agent beroperasi sebagai komponen interpretasi dan tool orchestration. Agent tidak memiliki akses langsung ke database dan tidak menjadi sumber kebenaran transaksi.

Seluruh operasi bisnis dijalankan melalui backend services dengan validasi, permission checks, dan audit logging.

WhatsApp diintegrasikan melalui adapter agar komunikasi eksternal tidak mengikat domain logic pada struktur API provider.

Arsitektur ini dipilih untuk menghasilkan MVP yang dapat dikembangkan, diuji, dan di-debug tanpa kompleksitas infrastruktur yang belum diperlukan.

**Core architectural principle:**

The workflow engine controls execution. The AI agent interprets and proposes actions. The business logic validates decisions. The database preserves the truth.

---

**Document Status:** Draft TDD v1.0

**Next Stage:** Database Design Specification, API Contracts, and Implementation Planning.

**Important Note:** Technology stack dan beberapa infrastructure decisions dalam dokumen ini masih berupa rekomendasi. Sebelum implementasi, keputusan tersebut harus diuji terhadap kebutuhan aktual, kemampuan tim, biaya, dan kompleksitas integrasi.