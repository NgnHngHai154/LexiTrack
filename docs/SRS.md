# SOFTWARE REQUIREMENTS SPECIFICATION (SRS)

**LexiTrack – Personal English Vocabulary Learning System**

- Version: 1.0
- Document status: Initial specification
- Language: Vietnamese

---

## 1. Introduction

### 1.1. Purpose

LexiTrack là hệ thống hỗ trợ người dùng học, quản lý và ghi nhớ từ vựng tiếng Anh một cách có hệ thống.

Hệ thống hướng đến việc giải quyết các vấn đề:

- Người học tra cứu từ vựng ở nhiều nguồn khác nhau nhưng không có nơi quản lý tập trung.
- Khó ghi nhớ từ vựng lâu dài do thiếu lịch ôn tập khoa học.
- Không theo dõi được tiến độ học tập và mức độ ghi nhớ của từng từ.
- Thiếu động lực duy trì thói quen học tiếng Anh hằng ngày.

Tài liệu này xác định các yêu cầu chức năng, yêu cầu phi chức năng, quy tắc nghiệp vụ và tiêu chí nghiệm thu của hệ thống.

### 1.2. Scope

Hệ thống cung cấp các nhóm chức năng chính:

- Quản lý tài khoản người dùng.
- Tra cứu và phân tích từ vựng.
- Quản lý từ vựng theo collection.
- Học từ mới và kiểm tra ghi nhớ.
- Ôn tập từ vựng bằng Spaced Repetition.
- Thống kê và phân tích kết quả học tập.
- Learning Tracker và Streak.
- Nhắc nhở lịch học.
- AI Learning Assistant.

### 1.3. Intended Audience

- Người học tiếng Anh ở trình độ A1–C2.
- Người học IELTS, TOEIC và tiếng Anh học thuật.
- Người muốn xây dựng hệ thống từ vựng cá nhân.
- Quản trị viên hệ thống.
- Nhóm phát triển và kiểm thử phần mềm.

### 1.4. Definitions

| Thuật ngữ | Ý nghĩa |
|---|---|
| Vocabulary | Từ vựng |
| Collection | Tệp hoặc nhóm từ vựng |
| CEFR | Khung trình độ ngôn ngữ A1–C2 |
| IPA | International Phonetic Alphabet |
| Collocation | Các từ thường kết hợp với nhau |
| SRS | Spaced Repetition System |
| Streak | Chuỗi ngày học liên tiếp |
| Mastered | Từ đã ghi nhớ tốt |
| Review | Hoạt động ôn tập |
| Retention | Khả năng ghi nhớ |

---

## 2. Overall Description

### 2.1. Product Perspective

LexiTrack là một ứng dụng web độc lập, có khả năng tích hợp các dịch vụ từ điển và mô hình AI bên ngoài.

Hệ thống bao gồm:

- **Frontend:** Giao diện tương tác với người dùng.
- **Backend:** Xử lý nghiệp vụ và quản lý dữ liệu.
- **Database:** Lưu trữ tài khoản, từ vựng, lịch sử học tập và thống kê.
- **External APIs:** Các dịch vụ tra cứu từ điển, dịch thuật và AI.

### 2.2. User Classes

**Guest**

- Truy cập trang giới thiệu.
- Đăng ký tài khoản.
- Đăng nhập.

**Registered User**

- Tra cứu từ vựng.
- Quản lý collection.
- Học và ôn tập từ vựng.
- Xem thống kê.
- Theo dõi streak.
- Thiết lập nhắc nhở.
- Sử dụng AI Assistant.

**Administrator**

- Quản lý tài khoản.
- Theo dõi tình trạng hoạt động hệ thống.
- Quản lý các cấu hình tích hợp bên ngoài.
- Theo dõi lỗi API và hệ thống.

### 2.3. Operating Environment

- Web browser: Chrome, Firefox, Edge, Safari.
- Desktop, tablet và mobile.
- Backend hỗ trợ REST API.
- Database quan hệ.
- Kết nối Internet để sử dụng các dịch vụ từ điển và AI.

---

## 3. Functional Requirements

### 3.1. Authentication and Account Management

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | Người dùng có thể đăng ký tài khoản. | High |
| FR-002 | Người dùng có thể đăng nhập và đăng xuất. | High |
| FR-003 | Người dùng có thể cập nhật thông tin cá nhân. | Medium |
| FR-004 | Người dùng có thể thay đổi mật khẩu. | Medium |
| FR-005 | Người dùng có thể thiết lập mục tiêu học tập mỗi ngày. | High |
| FR-006 | Người dùng có thể chọn múi giờ và thời gian nhắc học. | Medium |

### 3.2. Vocabulary Lookup and Dictionary

Đây là một trong những chức năng cốt lõi của hệ thống.

#### FR-007: Search Vocabulary

Người dùng nhập từ hoặc cụm từ tiếng Anh để tra cứu.

Hệ thống cần hỗ trợ:

- Tra cứu từ đơn.
- Tra cứu cụm từ.
- Tra cứu phrasal verbs.
- Tra cứu idioms.
- Tra cứu collocations.

#### FR-008: Multiple Dictionary Sources

Hệ thống tích hợp các nguồn thông tin:

| Source | Mục đích |
|---|---|
| Oxford Dictionary | Định nghĩa, IPA, ví dụ, từ loại |
| Google Translate | Dịch Anh – Việt và Việt – Anh |
| GPT | Giải thích ngữ cảnh, ví dụ và cách sử dụng |
| Gemini | Phân tích nghĩa, cách dùng và ngữ cảnh |

Hệ thống phải:

- Cho phép lựa chọn nguồn tra cứu.
- Hiển thị nguồn của từng thông tin.
- Phân biệt thông tin từ từ điển và nội dung do AI tạo.
- Cho phép người dùng chỉnh sửa kết quả trước khi lưu.
- Thông báo khi một nguồn không khả dụng.

Việc tích hợp phải thông qua API hoặc phương thức truy cập được nhà cung cấp cho phép, không tự động scraping các trang web.

#### FR-009: Vocabulary Information

Mỗi từ vựng cần hỗ trợ các thông tin:

| Field | Description |
|---|---|
| Word | Từ vựng |
| Meaning | Nghĩa tiếng Việt |
| Definition | Định nghĩa tiếng Anh |
| Part of Speech | Danh từ, động từ, tính từ... |
| UK IPA | Phiên âm Anh-Anh |
| US IPA | Phiên âm Anh-Mỹ |
| Audio | Phát âm âm thanh |
| Example | Câu ví dụ |
| Translation | Dịch nghĩa ví dụ |
| Collocations | Các cụm từ thường đi cùng |
| Synonyms | Từ đồng nghĩa |
| Antonyms | Từ trái nghĩa |
| Word Family | Họ từ |
| CEFR Level | A1, A2, B1, B2, C1, C2 |
| Difficulty | Mức độ khó |
| Source | Nguồn tra cứu |

Các trường có thể để trống khi nguồn dữ liệu không cung cấp thông tin.

#### FR-010: Pronunciation Learning

Hệ thống hỗ trợ:

- Hiển thị IPA.
- Phát âm audio.
- Chọn giọng Anh-Anh hoặc Anh-Mỹ nếu có dữ liệu.
- Phát âm chậm.
- Hướng dẫn cách đặt lưỡi, môi và vị trí tạo âm.
- Phân tích trọng âm.
- Nhận diện những lỗi phát âm thường gặp.
- Cho phép người dùng luyện đọc và ghi âm giọng nói nếu trình duyệt hỗ trợ.

#### FR-011: Vocabulary Classification

Hệ thống cho phép phân loại từ theo:

- CEFR Level.
- Part of Speech.
- Topic.
- Difficulty.
- Collection.
- Learning Status.

#### FR-012: Save Vocabulary

Người dùng có thể:

- Lưu từ vào collection.
- Tạo collection mới ngay khi lưu từ.
- Chọn nhiều collection cho một từ.
- Chỉnh sửa thông tin từ.
- Xóa từ.
- Đánh dấu từ yêu thích.
- Ghi chú cá nhân.
- Ghi nguồn tài liệu hoặc đường dẫn tham khảo.

Trường Source không bắt buộc.

### 3.3. Vocabulary Collection Management

#### FR-013: Create Collection

Người dùng có thể tạo các collection, ví dụ:

- IELTS Academic Vocabulary.
- IT Vocabulary.
- English for Daily Communication.
- Vocabulary from Books.
- Vocabulary from Research Papers.

Mỗi collection có:

- Tên.
- Mô tả.
- Màu sắc hoặc biểu tượng.
- Ngày tạo.
- Số lượng từ.
- Tiến độ hoàn thành.

#### FR-014: Manage Collection

Người dùng có thể:

- Chỉnh sửa collection.
- Xóa collection.
- Thêm hoặc xóa từ.
- Di chuyển từ giữa các collection.
- Tìm kiếm từ trong collection.
- Lọc theo CEFR và trạng thái học.
- Sắp xếp theo thời gian thêm hoặc mức độ khó.

#### FR-015: Import and Export

Hệ thống hỗ trợ:

- Import CSV.
- Export CSV.
- Import danh sách từ từ file.
- Kiểm tra từ bị trùng.
- Thông báo kết quả import.

### 3.4. Learning Module

#### FR-016: Daily Learning

Mặc định hệ thống đặt mục tiêu 5 từ mới mỗi ngày.

Người dùng có thể thay đổi mục tiêu.

Một phiên học bao gồm:

- Hiển thị từ mới.
- Hiển thị nghĩa và định nghĩa.
- Học phát âm.
- Học collocations.
- Xem ví dụ.
- Kiểm tra khả năng ghi nhớ.

#### FR-017: Learning Quiz

Hệ thống hỗ trợ nhiều dạng bài:

- Word → Meaning.
- Meaning → Word.
- Multiple Choice.
- Fill in the Blank.
- Complete the Sentence.
- Listen and Choose.
- Type the Correct Word.

#### FR-018: Learning Status

Mỗi từ có một trong các trạng thái:

| Status | Description |
|---|---|
| New | Chưa học |
| Learning | Đang học |
| Review | Đến hạn ôn tập |
| Mastered | Đã ghi nhớ tốt |
| Archived | Ngừng học |

Trạng thái phải được cập nhật dựa trên lịch sử học và kết quả kiểm tra, không chỉ dựa trên việc người dùng mở từ.

### 3.5. Spaced Repetition System

#### FR-019: Automatic Review Scheduling

Hệ thống tự động xác định thời điểm ôn tập dựa trên:

- Kết quả trả lời.
- Mức độ tự tin của người học.
- Số lần trả lời đúng.
- Số lần trả lời sai.
- Thời gian kể từ lần học trước.

#### FR-020: Review Intervals

- Hệ thống sử dụng thuật toán Spaced Repetition.
- Có thể triển khai FSRS hoặc thuật toán tương đương.
- Lịch ôn tập được điều chỉnh theo khả năng ghi nhớ của từng từ.

#### FR-021: Review Results

Sau mỗi lần ôn tập, người dùng đánh giá mức độ nhớ:

- **Again:** Không nhớ.
- **Hard:** Nhớ khó khăn.
- **Good:** Nhớ được.
- **Easy:** Nhớ rất tốt.

Hệ thống cập nhật lịch ôn tiếp theo tương ứng.

#### FR-022: Review Dashboard

Hiển thị:

- Số từ đến hạn hôm nay.
- Số từ quá hạn.
- Số từ đã ôn.
- Số từ trả lời sai.
- Số từ cần ưu tiên ôn lại.

### 3.6. Statistics and Analytics

#### FR-023: Dashboard Statistics

Dashboard hiển thị:

- Tổng số từ đã lưu.
- Tổng số từ đã học.
- Số từ đang học.
- Số từ đã Mastered.
- Số từ cần ôn.
- Số từ mới cần học hôm nay.
- Current Streak.
- Longest Streak.

#### FR-024: Daily Statistics

Thống kê theo ngày:

- Số từ mới đã học.
- Số từ đã ôn.
- Số câu trả lời đúng.
- Tỷ lệ chính xác.
- Thời gian học.
- Mục tiêu và tỷ lệ hoàn thành.

#### FR-025: Collection Statistics

Thống kê riêng từng collection:

- Tổng số từ.
- Số từ New.
- Số từ Learning.
- Số từ Review.
- Số từ Mastered.
- Tỷ lệ hoàn thành.
- Tiến độ theo thời gian.

#### FR-026: Vocabulary Retention Analytics

Hệ thống đánh giá khả năng ghi nhớ từng từ dựa trên:

- Số lần nhớ đúng.
- Số lần quên.
- Khoảng cách giữa các lần ôn.
- Lịch sử trả lời.
- Độ khó của từ.

Hệ thống phân nhóm:

- **Strong:** Ghi nhớ tốt.
- **Medium:** Có khả năng quên.
- **Weak:** Thường xuyên quên.
- **Critical:** Cần ưu tiên ôn tập.

#### FR-027: Learning Recommendations

Hệ thống đề xuất:

- Từ cần học lại.
- Từ thường xuyên trả lời sai.
- Collection cần tập trung.
- Chủ đề có nhiều từ chưa ghi nhớ.
- Từ mới phù hợp với trình độ hiện tại.

### 3.7. Learning Tracker and Streak

#### FR-028: Calendar Tracker

Giao diện dạng lịch tháng tương tự GitHub Contribution Calendar hoặc tracker trong hình tham khảo.

Mỗi ngày được biểu diễn bằng một ô.

Màu sắc thể hiện mức độ hoàn thành mục tiêu:

- **Chưa học:** Màu xám.
- **Học một phần:** Màu nhạt.
- **Hoàn thành mục tiêu:** Màu nổi bật.
- **Ngày học vượt mục tiêu:** Màu đậm hơn.

Khi nhấn vào một ngày, hệ thống hiển thị:

- Số từ mới đã học.
- Số từ đã ôn.
- Thời gian học.
- Tỷ lệ trả lời đúng.
- Danh sách từ đã học.

#### FR-029: Daily Goal

- Mục tiêu mặc định: 5 từ mới/ngày.
- Người dùng có thể tùy chỉnh.
- Một từ chỉ được tính vào mục tiêu khi người dùng hoàn thành hoạt động học và kiểm tra ghi nhớ hợp lệ.

#### FR-030: Streak

Streak tăng khi người dùng hoàn thành mục tiêu ngày.

Quy tắc:

- Hoàn thành đủ mục tiêu: Streak được duy trì hoặc tăng.
- Không hoàn thành: Streak bị ngắt.
- Không cộng nhiều lần trong cùng một ngày.
- Sử dụng múi giờ cá nhân.
- Không cho phép thay đổi dữ liệu lịch sử tùy ý để gian lận streak.

#### FR-031: Achievement

Các thành tựu có thể bao gồm:

- First Word: Học từ đầu tiên.
- 7-Day Streak.
- 30-Day Streak.
- 100 Words Learned.
- 500 Words Learned.
- First Mastered Collection.
- Perfect Review Session.

### 3.8. Notification and Reminder

#### FR-032: Learning Reminder

Người dùng thiết lập:

- Thời gian nhắc học mỗi ngày.
- Ngày trong tuần.
- Thời gian nhắc ôn tập.
- Thông báo khi có từ quá hạn.

#### FR-033: Streak Reminder

Hệ thống có thể nhắc khi:

- Người dùng chưa hoàn thành mục tiêu trong ngày.
- Gần đến thời điểm kết thúc ngày.
- Có nguy cơ mất streak.

#### FR-034: Notification Center

Người dùng xem:

- Thông báo học từ mới.
- Thông báo ôn tập.
- Thông báo thành tích.
- Thông báo hệ thống.

### 3.9. AI Learning Assistant

#### FR-035: Contextual Explanation

Người dùng có thể yêu cầu AI:

- Giải thích sự khác nhau giữa các từ gần nghĩa.
- Giải thích cách dùng trong ngữ cảnh.
- Phân tích cấu trúc câu.
- Đưa ra ví dụ học thuật.
- Tạo bài tập từ collection.
- Giải thích collocations.

#### FR-036: Personalized Learning

AI có thể dựa trên:

- Trình độ CEFR.
- Collection hiện tại.
- Các từ người dùng thường quên.
- Lịch sử học tập.

để tạo bài tập phù hợp.

AI không được tự động thay đổi dữ liệu từ vựng đã xác nhận mà không có sự đồng ý của người dùng.

---

## 4. Non-Functional Requirements

### 4.1. Performance

- Trang dashboard nên tải trong khoảng 3 giây trong điều kiện mạng và máy chủ bình thường.
- Các thao tác CRUD thông thường nên phản hồi trong khoảng 2 giây.
- Kết quả tra cứu từ cache nên hiển thị nhanh.
- Các yêu cầu AI có thể mất nhiều thời gian hơn và phải có loading state.

### 4.2. Security

- Mật khẩu phải được hash an toàn.
- API cần xác thực và phân quyền.
- Người dùng chỉ được truy cập dữ liệu của chính mình.
- API key của GPT, Gemini và các dịch vụ khác phải lưu ở backend.
- Chống SQL Injection, XSS và CSRF phù hợp với kiến trúc triển khai.
- Giới hạn tần suất gọi API AI.

### 4.3. Reliability

- Không làm mất lịch sử học khi cập nhật từ vựng.
- Đảm bảo tính nhất quán khi cập nhật streak.
- Có cơ chế retry khi API bên ngoài lỗi.
- Có backup database.

### 4.4. Usability

- Giao diện trực quan.
- Responsive trên desktop và mobile.
- Có Dark Mode.
- Hỗ trợ tìm kiếm và lọc nhanh.
- Các trạng thái học phải dễ phân biệt.

### 4.5. Maintainability

- Phân chia frontend, backend và database.
- Tách biệt các dịch vụ tích hợp từ điển.
- Có logging và xử lý exception.
- Có unit test và integration test.

### 4.6. Privacy

- Dữ liệu học tập thuộc quyền quản lý của người dùng.
- Không gửi thông tin cá nhân không cần thiết đến AI.
- Cho phép xuất dữ liệu cá nhân.
- Có thể yêu cầu xóa tài khoản và dữ liệu.

---

## 5. Business Rules

| ID | Rule |
|---|---|
| BR-001 | Mỗi từ vựng thuộc về một người dùng. |
| BR-002 | Một từ có thể thuộc nhiều collection. |
| BR-003 | Source của từ vựng không bắt buộc. |
| BR-004 | Một từ có thể có nhiều nghĩa và nhiều từ loại. |
| BR-005 | Mỗi từ có lịch sử học riêng. |
| BR-006 | Một ngày chỉ có một trạng thái streak chính thức. |
| BR-007 | Mục tiêu mặc định là 5 từ mới/ngày. |
| BR-008 | Ôn tập không tự động được tính là từ mới. |
| BR-009 | Mastered phải dựa trên lịch sử ghi nhớ, không dựa trên thao tác đánh dấu thủ công đơn thuần. |
| BR-010 | Dữ liệu thống kê phải được tính từ lịch sử hoạt động. |
| BR-011 | Thời gian học được xác định theo timezone người dùng. |
| BR-012 | Không cho phép tính trùng một từ vào mục tiêu ngày. |

---

## 6. Main Use Cases

### UC-01: Tra cứu và lưu từ vựng

**Actor:** Registered User

**Precondition:** Người dùng đã đăng nhập.

**Main Flow:**

1. Người dùng mở Dictionary.
2. Nhập từ cần tra cứu.
3. Hệ thống gọi các nguồn từ điển được cấu hình.
4. Hệ thống hiển thị nghĩa, IPA, phát âm, collocations và CEFR.
5. Người dùng chọn collection.
6. Người dùng nhập Source nếu muốn.
7. Người dùng xác nhận lưu.
8. Hệ thống lưu từ và thông tin liên quan.

**Alternative Flow:**

- Nếu một API không hoạt động, hệ thống thông báo và sử dụng các nguồn còn lại.
- Nếu từ đã tồn tại, hệ thống đề xuất cập nhật hoặc thêm vào collection khác.

**Postcondition:** Từ vựng được lưu thành công.

### UC-02: Học từ mới

**Actor:** Registered User

**Main Flow:**

1. Người dùng mở Daily Learning.
2. Hệ thống lấy danh sách từ mới.
3. Người dùng học từng từ.
4. Hệ thống hiển thị thông tin từ.
5. Người dùng thực hiện bài kiểm tra.
6. Hệ thống ghi nhận kết quả.
7. Hệ thống cập nhật trạng thái và tiến độ.

**Postcondition:** Hoạt động học được ghi nhận.

### UC-03: Ôn tập từ vựng

1. Người dùng mở Review.
2. Hệ thống lấy các từ đến hạn.
3. Người dùng trả lời câu hỏi.
4. Người dùng đánh giá mức độ ghi nhớ.
5. Hệ thống cập nhật lịch ôn tiếp theo.
6. Hệ thống lưu kết quả.

### UC-04: Theo dõi Streak

1. Người dùng mở Learning Tracker.
2. Hệ thống hiển thị lịch tháng.
3. Người dùng chọn một ngày.
4. Hệ thống hiển thị lịch sử học.
5. Khi đạt mục tiêu, hệ thống cập nhật trạng thái hoàn thành ngày.
6. Streak được tính toán lại.

### UC-05: Xem thống kê

1. Người dùng mở Statistics.
2. Chọn khoảng thời gian.
3. Chọn collection hoặc tất cả.
4. Hệ thống truy vấn lịch sử học.
5. Hệ thống hiển thị biểu đồ và số liệu.

---

## 7. Acceptance Criteria

| ID | Acceptance Criteria |
|---|---|
| AC-001 | Tra cứu một từ có thể trả về thông tin từ các nguồn khả dụng. |
| AC-002 | Người dùng có thể lưu từ vào collection. |
| AC-003 | Người dùng có thể để trống Source. |
| AC-004 | Một từ có thể nằm trong nhiều collection. |
| AC-005 | Hệ thống lên lịch ôn tập sau mỗi lần kiểm tra. |
| AC-006 | Từ đến hạn được hiển thị trong Review Dashboard. |
| AC-007 | Thống kê theo ngày và collection chính xác với lịch sử hoạt động. |
| AC-008 | Tracker hiển thị đúng tiến độ từng ngày. |
| AC-009 | Hoàn thành đủ mục tiêu 5 từ mới sẽ kích hoạt streak. |
| AC-010 | Không tính trùng từ vào mục tiêu ngày. |
| AC-011 | API key không xuất hiện trong frontend. |
| AC-012 | Người dùng không thể truy cập dữ liệu tài khoản khác. |

---

## 8. Future Enhancements

- **OCR:** Trích xuất từ vựng từ hình ảnh và tài liệu.
- **PDF Vocabulary Extractor:** Tự động lấy từ từ PDF.
- **Browser Extension:** Lưu từ khi đọc website.
- AI Speaking Practice.
- AI Writing Practice.
- Word Association Map.
- Learning Leaderboard.
- Đồng bộ hóa dữ liệu đa thiết bị.
- Offline Learning Mode.

---

## 9. Out of Scope for Initial Release

- Mạng xã hội học tiếng Anh.
- Lớp học trực tuyến.
- Hệ thống thanh toán.
- Thi IELTS mô phỏng đầy đủ.
- Nhận diện giọng nói chuyên sâu theo chuẩn chấm điểm IELTS.

Các chức năng này có thể được xem xét trong những phiên bản sau.