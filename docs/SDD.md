# SOFTWARE DESIGN DESCRIPTION (SDD)

**LexiTrack – Personal English Vocabulary Learning System**

- Version: 1.0
- Related document: LexiTrack SRS v1.0
- Language: Vietnamese

---

## 1. Introduction

### 1.1. Purpose

Tài liệu mô tả thiết kế kỹ thuật của LexiTrack, bao gồm:

- Kiến trúc hệ thống.
- Công nghệ sử dụng.
- Thiết kế database.
- Thiết kế API.
- Thiết kế các module.
- Thuật toán học và ôn tập.
- Thiết kế giao diện.
- Bảo mật và triển khai.

### 1.2. Design Goals

Các mục tiêu thiết kế:

- Dễ mở rộng chức năng.
- Dễ tích hợp nhiều nguồn từ điển.
- Dữ liệu học tập phải nhất quán.
- Tối ưu tốc độ tra cứu.
- Hỗ trợ nhiều người dùng.
- Có thể bổ sung AI và các thuật toán học tập trong tương lai.

---

## 2. Technology Stack

### 2.1. Proposed Technology

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | Next.js | Xây dựng giao diện |
| Language | TypeScript | Type safety |
| UI | Tailwind CSS | Styling |
| Components | shadcn/ui | UI components |
| Backend | FastAPI | REST API |
| Language | Python | Backend logic |
| ORM | SQLAlchemy | Database interaction |
| Database | PostgreSQL | Persistent storage |
| Cache | Redis | Cache từ điển dùng chung |
| Background Jobs | Celery (giai đoạn sau) | Nhắc lịch và tác vụ nền |
| Authentication | JWT | Xác thực |
| AI | OpenAI API / Gemini API | AI Assistant |
| Dictionary | Oxford API / Google Translate API | Tra cứu từ |
| Deployment | Docker | Containerization |

### 2.2. Architecture Style

Hệ thống sử dụng **Modular Monolith Architecture**.

Các module được phân chia rõ ràng nhưng triển khai trong cùng một backend application.

Lựa chọn này phù hợp với giai đoạn đầu vì:

- Dễ phát triển.
- Dễ kiểm thử.
- Không cần vận hành nhiều microservices.
- Có thể tách thành các services độc lập khi hệ thống mở rộng.

---

## 3. System Architecture

### 3.1. High-Level Architecture

```mermaid
flowchart TB
    U[User]
    FE[Next.js Frontend]
    API[FastAPI Backend]

    AUTH[Authentication Module]
    VOC[Vocabulary Module]
    COL[Collection Module]
    LEARN[Learning Module]
    REVIEW[Spaced Repetition Module]
    STAT[Statistics Module]
    TRACK[Tracker Module]
    NOTI[Notification Module]
    AI[AI Assistant Module]
    DICT[Dictionary Integration Module]

    DB[(PostgreSQL)]
    CACHE[(Redis)]
    JOB[Celery Worker]

    OXF[Oxford API]
    GOOGLE[Google Translation API]
    GPT[OpenAI API]
    GEMINI[Gemini API]

    U --> FE
    FE --> API

    API --> AUTH
    API --> VOC
    API --> COL
    API --> LEARN
    API --> REVIEW
    API --> STAT
    API --> TRACK
    API --> NOTI
    API --> AI
    API --> DICT

    AUTH --> DB
    VOC --> DB
    COL --> DB
    LEARN --> DB
    REVIEW --> DB
    STAT --> DB
    TRACK --> DB
    NOTI --> DB

    DICT --> OXF
    DICT --> GOOGLE
    AI --> GPT
    AI --> GEMINI

    API --> CACHE
    CACHE --> JOB
    JOB --> DB
    JOB --> NOTI
```

### 3.2. Component Responsibilities

**Authentication Module**

- Đăng ký.
- Đăng nhập.
- JWT.
- Phân quyền.
- Quản lý thông tin người dùng.

**Vocabulary Module**

- Tạo, đọc, cập nhật, xóa từ.
- Tra cứu từ.
- Lưu thông tin từ.
- Quản lý trạng thái từ.

**Collection Module**

- Tạo collection.
- Quản lý danh sách từ.
- Phân loại từ.
- Thống kê collection.

**Learning Module**

- Tạo phiên học.
- Lấy từ mới.
- Tạo bài kiểm tra.
- Ghi nhận kết quả.

**Review Module**

- Lấy từ đến hạn.
- Tính toán lịch ôn.
- Cập nhật mức độ ghi nhớ.

**Statistics Module**

- Tổng hợp dữ liệu.
- Tạo biểu đồ.
- Thống kê theo collection và ngày.

**Tracker Module**

- Tính streak.
- Theo dõi daily goal.
- Quản lý achievement.

**Notification Module**

- Lên lịch nhắc học.
- Nhắc từ đến hạn.
- Nhắc streak.

**Dictionary Integration Module**

- Gọi các nguồn từ điển.
- Chuẩn hóa kết quả.
- Xử lý lỗi API.
- Cache dữ liệu tra cứu.

**AI Assistant Module**

- Giải thích từ.
- Tạo ví dụ.
- So sánh từ.
- Tạo bài tập.
- Cá nhân hóa nội dung.

---

## 4. Database Design

### 4.1. Database Overview

Sử dụng PostgreSQL.

Thiết kế database theo hướng chuẩn hóa dữ liệu, hạn chế trùng lặp và đảm bảo khả năng truy vấn lịch sử học tập.

### 4.2. Main Entities

#### 1. users

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| email | VARCHAR | Email |
| password_hash | VARCHAR | Mật khẩu đã hash |
| full_name | VARCHAR | Họ tên |
| timezone | VARCHAR | Múi giờ |
| daily_goal | INTEGER | Mục tiêu từ mới/ngày |
| reminder_time | TIME | Giờ nhắc học |
| created_at | TIMESTAMP | Ngày tạo |

#### 2. collections

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Foreign Key |
| name | VARCHAR | Tên collection |
| description | TEXT | Mô tả |
| color | VARCHAR | Màu sắc |
| icon | VARCHAR | Biểu tượng |
| created_at | TIMESTAMP | Ngày tạo |

#### 3. vocabularies

Lưu thông tin từ vựng gốc.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| word | VARCHAR | Từ vựng |
| normalized_word | VARCHAR | Từ chuẩn hóa |
| source | TEXT | Nguồn tham khảo |
| notes | TEXT | Ghi chú |
| created_at | TIMESTAMP | Ngày tạo |
| updated_at | TIMESTAMP | Ngày cập nhật |

#### 4. vocabulary_senses

Một từ có thể có nhiều nghĩa và nhiều từ loại.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| vocabulary_id | UUID | Foreign Key |
| part_of_speech | VARCHAR | Từ loại |
| meaning_vi | TEXT | Nghĩa tiếng Việt |
| definition_en | TEXT | Định nghĩa tiếng Anh |
| cefr_level | VARCHAR | A1–C2 |
| example_en | TEXT | Ví dụ |
| example_vi | TEXT | Dịch ví dụ |

#### 5. vocabulary_pronunciations

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| sense_id | UUID | Foreign Key |
| accent | VARCHAR | UK / US |
| ipa | VARCHAR | Phiên âm |
| audio_url | TEXT | Audio |
| source_name | VARCHAR | Nguồn |

#### 6. vocabulary_relations

Lưu các quan hệ từ vựng.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| sense_id | UUID | Foreign Key |
| relation_type | VARCHAR | Synonym / Antonym / Word Family |
| related_word | VARCHAR | Từ liên quan |

#### 7. vocabulary_collocations

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| sense_id | UUID | Foreign Key |
| phrase | VARCHAR | Collocation |
| meaning | TEXT | Nghĩa |
| example | TEXT | Ví dụ |

#### 8. collection_vocabularies

Bảng trung gian thể hiện quan hệ nhiều-nhiều.

| Column | Type | Description |
|---|---|---|
| collection_id | UUID | Foreign Key |
| vocabulary_id | UUID | Foreign Key |
| added_at | TIMESTAMP | Thời gian thêm |

Primary Key: `(collection_id, vocabulary_id)`.

#### 9. user_vocabulary_progress

Lưu trạng thái học riêng của người dùng đối với mỗi từ.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| vocabulary_id | UUID | Foreign Key |
| status | VARCHAR | New / Learning / Review / Mastered / Archived |
| stability | FLOAT | Độ ổn định ghi nhớ |
| difficulty | FLOAT | Độ khó ghi nhớ |
| next_review_at | TIMESTAMP | Lịch ôn tiếp |
| last_reviewed_at | TIMESTAMP | Lần ôn gần nhất |
| repetitions | INTEGER | Số lần ôn |
| lapses | INTEGER | Số lần quên |
| updated_at | TIMESTAMP | Cập nhật |

Unique constraint: `(user_id, vocabulary_id)`.

#### 10. study_sessions

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| session_type | VARCHAR | Learning / Review / Quiz |
| started_at | TIMESTAMP | Bắt đầu |
| completed_at | TIMESTAMP | Kết thúc |
| total_words | INTEGER | Số từ |
| correct_answers | INTEGER | Số câu đúng |

#### 11. study_records

Lưu từng lần học hoặc kiểm tra một từ.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| session_id | UUID | Foreign Key |
| user_id | UUID | Owner |
| vocabulary_id | UUID | Foreign Key |
| is_correct | BOOLEAN | Kết quả |
| rating | VARCHAR | Again / Hard / Good / Easy |
| response_time_ms | INTEGER | Thời gian trả lời |
| studied_at | TIMESTAMP | Thời điểm học |

#### 12. daily_activities

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| activity_date | DATE | Ngày hoạt động |
| new_words_completed | INTEGER | Từ mới hoàn thành |
| reviewed_words | INTEGER | Từ đã ôn |
| correct_answers | INTEGER | Số câu đúng |
| study_minutes | INTEGER | Thời gian học |
| goal_completed | BOOLEAN | Hoàn thành mục tiêu |

Unique constraint: `(user_id, activity_date)`.

#### 13. user_streaks

| Column | Type | Description |
|---|---|---|
| user_id | UUID | Primary Key |
| current_streak | INTEGER | Streak hiện tại |
| longest_streak | INTEGER | Streak dài nhất |
| last_completed_date | DATE | Ngày hoàn thành gần nhất |

#### 14. achievements

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| code | VARCHAR | Achievement code |
| name | VARCHAR | Tên thành tích |
| description | TEXT | Mô tả |
| requirement | JSONB | Điều kiện |

#### 15. user_achievements

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| achievement_id | UUID | Foreign Key |
| unlocked_at | TIMESTAMP | Thời điểm đạt |

#### 16. notifications

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Owner |
| title | VARCHAR | Tiêu đề |
| content | TEXT | Nội dung |
| type | VARCHAR | Loại thông báo |
| scheduled_at | TIMESTAMP | Thời gian gửi |
| is_read | BOOLEAN | Trạng thái đọc |

#### 17. dictionary_cache

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| normalized_word | VARCHAR | Từ tra cứu |
| provider | VARCHAR | Nguồn |
| response_data | JSONB | Kết quả |
| expires_at | TIMESTAMP | Thời hạn cache |

#### 18. dictionary_sources

Lưu nguồn của từng thông tin tra cứu.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary Key |
| sense_id | UUID | Foreign Key |
| provider | VARCHAR | Oxford / Google / GPT / Gemini |
| field_name | VARCHAR | Trường thông tin |
| source_url | TEXT | URL tham khảo |
| fetched_at | TIMESTAMP | Thời gian lấy dữ liệu |

---

## 5. Entity Relationship Design

```mermaid
erDiagram
    USERS ||--o{ COLLECTIONS : owns
    USERS ||--o{ VOCABULARIES : owns
    USERS ||--o{ USER_VOCABULARY_PROGRESS : tracks
    USERS ||--o{ STUDY_SESSIONS : creates
    USERS ||--o{ DAILY_ACTIVITIES : records
    USERS ||--|| USER_STREAKS : has

    VOCABULARIES ||--o{ VOCABULARY_SENSES : contains
    VOCABULARY_SENSES ||--o{ VOCABULARY_PRONUNCIATIONS : has
    VOCABULARY_SENSES ||--o{ VOCABULARY_RELATIONS : relates
    VOCABULARY_SENSES ||--o{ VOCABULARY_COLLOCATIONS : contains
    VOCABULARY_SENSES ||--o{ DICTIONARY_SOURCES : sourced_by

    COLLECTIONS ||--o{ COLLECTION_VOCABULARIES : contains
    VOCABULARIES ||--o{ COLLECTION_VOCABULARIES : belongs_to

    VOCABULARIES ||--o{ USER_VOCABULARY_PROGRESS : tracked_by
    STUDY_SESSIONS ||--o{ STUDY_RECORDS : contains
    VOCABULARIES ||--o{ STUDY_RECORDS : studied
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ USER_ACHIEVEMENTS : earns
    ACHIEVEMENTS ||--o{ USER_ACHIEVEMENTS : defines
```

---

## 6. Backend API Design

Base URL: `/api/v1`

### 6.1. Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | /auth/register | Đăng ký |
| POST | /auth/login | Đăng nhập |
| POST | /auth/refresh | Refresh token |
| POST | /auth/logout | Đăng xuất |
| GET | /users/me | Thông tin cá nhân |
| PATCH | /users/me | Cập nhật tài khoản |

### 6.2. Vocabulary

| Method | Endpoint | Description |
|---|---|---|
| GET | /vocabularies | Danh sách từ |
| POST | /vocabularies | Thêm từ |
| GET | /vocabularies/{id} | Chi tiết từ |
| PATCH | /vocabularies/{id} | Cập nhật |
| DELETE | /vocabularies/{id} | Xóa |
| GET | /dictionary/search?q=... | Tra cứu |
| POST | /dictionary/explain | AI giải thích |
| POST | /dictionary/pronunciation | Lấy hướng dẫn phát âm |

### 6.3. Collections

| Method | Endpoint | Description |
|---|---|---|
| GET | /collections | Danh sách collection |
| POST | /collections | Tạo collection |
| GET | /collections/{id} | Chi tiết collection |
| PATCH | /collections/{id} | Cập nhật |
| DELETE | /collections/{id} | Xóa |
| POST | /collections/{id}/words | Thêm từ |
| DELETE | /collections/{id}/words/{word_id} | Xóa từ khỏi collection |

### 6.4. Learning and Review

| Method | Endpoint | Description |
|---|---|---|
| GET | /learning/today | Danh sách từ mới hôm nay |
| POST | /learning/sessions | Tạo phiên học |
| POST | /learning/sessions/{id}/complete | Hoàn thành phiên |
| GET | /review/due | Từ đến hạn |
| POST | /review/submit | Gửi kết quả ôn |
| GET | /learning/history | Lịch sử học |

### 6.5. Statistics and Tracker

| Method | Endpoint | Description |
|---|---|---|
| GET | /statistics/overview | Tổng quan |
| GET | /statistics/daily | Thống kê ngày |
| GET | /statistics/collections | Thống kê collection |
| GET | /statistics/retention | Mức độ ghi nhớ |
| GET | /tracker/calendar | Dữ liệu lịch |
| GET | /tracker/streak | Thông tin streak |
| GET | /achievements | Thành tích |

### 6.6. Notifications

| Method | Endpoint | Description |
|---|---|---|
| GET | /notifications | Danh sách thông báo |
| PATCH | /notifications/{id}/read | Đánh dấu đã đọc |
| GET | /reminders | Cấu hình nhắc học |
| PATCH | /reminders | Cập nhật nhắc học |

---

## 7. Core Algorithms

### 7.1. Spaced Repetition Algorithm

Đề xuất sử dụng **FSRS (Free Spaced Repetition Scheduler)**.

Mỗi từ được quản lý bằng các thông số:

- **Stability:** Độ ổn định ghi nhớ.
- **Difficulty:** Độ khó.
- **Retrievability:** Khả năng nhớ tại thời điểm hiện tại.

Quy trình:

```mermaid
flowchart TD
    A[User reviews a word]
    B[Show question]
    C[User submits answer]
    D[Evaluate answer]
    E[User selects Again/Hard/Good/Easy]
    F[FSRS calculates next interval]
    G[Update progress]
    H[Save next review time]
    I[Finish]

    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Pseudocode:

```python
def review_word(card, rating, current_time):
    updated_card, review_log = fsrs_scheduler.review(
        card=card,
        rating=rating,
        now=current_time
    )

    save_progress(updated_card)
    save_review_log(review_log)

    return updated_card.due
```

> **Lưu ý:** Cần sử dụng thư viện FSRS tương thích và kiểm tra cách lưu trạng thái giữa các phiên bản thuật toán.

### 7.2. Daily Goal Algorithm

Mục tiêu mặc định là 5 từ mới.

```python
def calculate_daily_goal(user, activity):
    goal = user.daily_goal

    completed = activity.new_words_completed

    return {
        "goal": goal,
        "completed": completed,
        "remaining": max(0, goal - completed),
        "is_completed": completed >= goal
    }
```

Điều kiện ghi nhận từ mới:

- Từ thuộc danh sách học mới của ngày.
- Người dùng đã hoàn thành bước kiểm tra ghi nhớ.
- Từ chưa được tính vào mục tiêu ngày.
- Bản ghi hoạt động được lưu thành công.

### 7.3. Streak Algorithm

```python
def update_streak(user, activity_date):
    if not activity_meets_daily_goal(user, activity_date):
        return

    streak = get_user_streak(user.id)

    if streak.last_completed_date == activity_date:
        return

    if streak.last_completed_date == activity_date - 1 day:
        streak.current_streak += 1
    else:
        streak.current_streak = 1

    streak.longest_streak = max(
        streak.longest_streak,
        streak.current_streak
    )

    streak.last_completed_date = activity_date

    save(streak)
```

- Việc cập nhật streak phải thực hiện trong transaction để tránh cộng trùng khi có nhiều request đồng thời.
- Ngày hoạt động phải được xác định theo timezone của người dùng.

### 7.4. Retention Classification

Hệ thống phân loại mức độ ghi nhớ dựa trên dữ liệu ôn tập và dự đoán của FSRS.

Không nên chỉ sử dụng số lần trả lời đúng để kết luận người dùng đã nhớ từ.

Có thể sử dụng:

- Retrievability.
- Số lần quên.
- Lịch sử review.
- Thời gian từ lần ôn gần nhất.

Các nhãn Strong, Medium, Weak, Critical là lớp phân loại hiển thị do hệ thống quy định, không phải các nhãn tiêu chuẩn bắt buộc của FSRS.

---

## 8. Dictionary and AI Integration Design

### 8.1. Provider Architecture

Thiết kế theo **Adapter Pattern**.

Mỗi nguồn tra cứu có một adapter riêng.

```mermaid
flowchart TD
    A[Dictionary Service]
    B[Oxford Adapter]
    C[Google Translation Adapter]
    D[OpenAI Adapter]
    E[Gemini Adapter]
    F[Normalization Service]
    G[Unified Vocabulary Result]

    A --> B
    A --> C
    A --> D
    A --> E

    B --> F
    C --> F
    D --> F
    E --> F

    F --> G
```

### 8.2. Unified Response Schema

Các nguồn trả về dữ liệu theo cấu trúc khác nhau.

Backend cần chuẩn hóa thành một schema thống nhất.

Ví dụ:

```json
{
  "word": "meticulous",
  "senses": [
    {
      "part_of_speech": "adjective",
      "meaning_vi": "Tỉ mỉ, cẩn thận",
      "definition_en": "Showing great attention to detail",
      "cefr_level": "C1",
      "pronunciations": [
        {
          "accent": "UK",
          "ipa": "/məˈtɪkjələs/"
        }
      ],
      "collocations": [
        "meticulous planning",
        "meticulous attention to detail"
      ],
      "examples": [
        {
          "sentence": "She is meticulous about her work.",
          "translation": "Cô ấy rất tỉ mỉ trong công việc."
        }
      ],
      "sources": [
        {
          "provider": "Oxford",
          "field": "definition_en"
        }
      ]
    }
  ]
}
```

Đây là schema minh họa, không phải dữ liệu được đảm bảo luôn có sẵn từ các nhà cung cấp.

### 8.3. Source Priority

Đề xuất:

- **Oxford:** Định nghĩa, IPA, từ loại và ví dụ khi API cung cấp.
- **Google Translate:** Dịch nghĩa.
- **GPT/Gemini:** Giải thích, phân tích ngữ cảnh, tạo bài tập và hướng dẫn bổ sung.

Không mặc định coi nội dung AI là dữ liệu từ điển đã được xác minh.

Mỗi trường cần có metadata về nguồn, trạng thái xác minh và thời điểm cập nhật.

### 8.4. Error Handling

- **Timeout:** Dừng request sau thời gian giới hạn.
- **Rate Limit:** Retry theo exponential backoff.
- **Provider Unavailable:** Chuyển sang nguồn khác.
- **Cache Hit:** Sử dụng dữ liệu cache còn hạn.
- **Missing Data:** Hiển thị thông tin chưa có thay vì tự tạo dữ liệu giả.

API key phải được quản lý ở backend bằng environment variables hoặc secret manager.

---

## 9. Frontend Design

### 9.1. Main Navigation

Sidebar:

- Dashboard.
- Dictionary.
- My Vocabulary.
- Collections.
- Learn Today.
- Review.
- Statistics.
- Learning Tracker.
- AI Assistant.
- Settings.

### 9.2. Dashboard

Các thành phần:

- Greeting.
- Daily Goal.
- Current Streak.
- Words Learned.
- Words to Review.
- Weekly Progress.
- Recent Collections.
- Learning Recommendations.

### 9.3. Dictionary Page

Layout đề xuất:

```text
------------------------------------------------
Search vocabulary...
------------------------------------------------
Word: Meticulous
CEFR: C1

Pronunciation:
UK IPA / US IPA
[Play UK] [Play US]

Meaning:
Tỉ mỉ, cẩn thận

Definition:
...

Part of Speech:
Adjective

Collocations:
- Meticulous planning
- Meticulous attention to detail

Examples:
...

Synonyms / Antonyms:
...

Source:
Oxford / Google / AI

Collection:
[Select Collection]

Source Note:
[Optional input]

[Save Vocabulary]
------------------------------------------------
```

### 9.4. Collection Page

- Collection cards.
- Progress bar.
- Total words.
- Mastered words.
- Words to review.
- Search and filter.
- Sort options.

### 9.5. Learning Page

Thiết kế flashcard:

**Front:**

- Word.
- Pronunciation.
- Audio.

**Back:**

- Meaning.
- Definition.
- Collocations.
- Examples.

Sau khi học, người dùng thực hiện quiz.

### 9.6. Review Page

- Số từ đến hạn.
- Số từ quá hạn.
- Flashcard.
- Quiz.
- Rating Again / Hard / Good / Easy.

### 9.7. Statistics Page

Biểu đồ:

- Daily words learned.
- Weekly learning activity.
- Accuracy rate.
- Retention rate.
- Collection completion.
- CEFR distribution.
- Review performance.

### 9.8. Learning Tracker Page

Thiết kế calendar tương tự ảnh tham khảo.

Mỗi ô ngày hiển thị mức độ hoàn thành mục tiêu.

Ví dụ:

```text
          December 2026

  Mon Tue Wed Thu Fri Sat Sun

                    1   2   3
   4   5   6   7   8   9  10
  11  12  13  14  15  16  17
  18  19  20  21  22  23  24
  25  26  27  28  29  30  31

  Current Streak: 7 days
  Longest Streak: 21 days

  Today's Goal: 5/5 words
```

Khi click vào một ô, hiển thị chi tiết hoạt động trong ngày.

---

## 10. Security Design

### 10.1. Authentication

- JWT access token.
- Refresh token.
- Password hashing bằng Argon2 hoặc bcrypt.
- Token expiration.

### 10.2. Authorization

- Mọi truy vấn dữ liệu cá nhân phải được kiểm tra `user_id`.
- Không cho phép người dùng truy cập collection, vocabulary hoặc study history của người khác.

### 10.3. API Security

- HTTPS.
- Input validation.
- Rate limiting.
- CORS configuration.
- SQLAlchemy parameterized queries.
- Không trả API key về frontend.
- Giới hạn kích thước request.
- Logging các thao tác quan trọng.

### 10.4. AI Security

- Không đưa API key vào prompt.
- Giới hạn token.
- Kiểm tra dữ liệu đầu ra.
- Không thực thi nội dung do AI tạo.
- Yêu cầu người dùng xác nhận trước khi lưu nội dung AI vào dữ liệu chính thức.

---

## 11. Deployment Architecture

```mermaid
flowchart TD
    A[User Browser]
    B[Next.js Application]
    C[FastAPI Application]
    D[(PostgreSQL)]
    E[(Redis)]
    F[Celery Worker]
    G[External APIs]

    A --> B
    B --> C
    C --> D
    C --> E
    E --> F
    C --> G
    F --> D
```

Docker Compose có thể quản lý:

- frontend
- backend
- postgres
- redis

Trong MVP hiện tại, Compose khởi chạy bốn dịch vụ này; Celery, notification và AI trong các sơ đồ là thiết kế cho giai đoạn sau.

Môi trường triển khai:

- Development.
- Testing.
- Production.

---

## 12. Testing Strategy

### 12.1. Unit Testing

Kiểm thử:

- Tính toán daily goal.
- Tính streak.
- Chuyển trạng thái từ.
- Tính lịch ôn tập.
- Chuẩn hóa dữ liệu từ điển.

### 12.2. Integration Testing

Kiểm thử:

- API và database.
- Đăng nhập và xác thực.
- Dictionary adapters.
- AI providers.
- Learning và review flow.
- Notification scheduler.

### 12.3. End-to-End Testing

Các luồng chính:

- Đăng ký và đăng nhập.
- Tra cứu và lưu từ.
- Tạo collection.
- Học 5 từ mới.
- Hoàn thành mục tiêu.
- Kiểm tra streak.
- Ôn tập từ đến hạn.
- Xem thống kê.

### 12.4. Acceptance Testing

Đối chiếu các chức năng đã triển khai với các yêu cầu FR và AC trong tài liệu SRS.

---

## 13. Development Roadmap

### Phase 1 – Core System

- Authentication.
- Vocabulary CRUD.
- Collection management.
- Dictionary lookup.
- Basic dashboard.

### Phase 2 – Learning System

- Daily learning.
- Flashcards.
- Quiz.
- Learning history.
- Vocabulary status.

### Phase 3 – Smart Review

- FSRS.
- Review scheduling.
- Review dashboard.
- Retention analytics.

### Phase 4 – Gamification

- Calendar tracker.
- Daily goal.
- Streak.
- Achievement.
- Reminder.

### Phase 5 – AI Features

- GPT/Gemini integration.
- AI explanations.
- AI-generated examples.
- AI quiz generation.
- Personalized recommendations.

### Phase 6 – Optimization

- Import/export.
- Performance optimization.
- Caching.
- Offline support.
- Mobile optimization.

---

## 14. Future Technical Improvements

- Tách AI Service thành module độc lập.
- Hỗ trợ nhiều thuật toán SRS.
- Hỗ trợ tìm kiếm từ vựng bằng full-text search.
- Sử dụng vector embeddings để tìm từ liên quan theo ngữ nghĩa.
- Tích hợp OCR và PDF extraction.
- Hỗ trợ PWA.
- Đồng bộ dữ liệu nhiều thiết bị.
- Phân tích xu hướng học tập dài hạn.

---

## 15. Design Decisions and Constraints

- Modular Monolith được ưu tiên trong giai đoạn đầu.
- PostgreSQL là nguồn dữ liệu chính.
- Redis chỉ dùng cho cache và xử lý tác vụ, không thay thế database.
- FSRS được đề xuất làm thuật toán ôn tập.
- Các API từ điển phải được tích hợp theo điều khoản của nhà cung cấp.
- Kết quả AI phải được phân biệt với dữ liệu từ điển chính thống.
- Streak được tính từ hoạt động học hợp lệ.
- Thống kê phải dựa trên `study_records` và `daily_activities`, không chỉ dựa vào trạng thái hiện tại của từ.
- Việc cập nhật tiến độ và streak cần đảm bảo transaction và idempotency.
- Thiết kế database cần hỗ trợ mở rộng trong tương lai.