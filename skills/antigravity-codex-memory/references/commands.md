# API bộ nhớ

Ví dụ PowerShell. Dùng đường dẫn script từ thư mục skill đang đọc:

```powershell
$bridgeMemory = 'C:\path\to\antigravity-codex-memory\scripts\bridge_memory.py'
$bridgeWorkspace = (Get-Location).Path
python $bridgeMemory --workspace $bridgeWorkspace init
```

Không đặt dữ liệu riêng của task trong thư mục skill; nó thuộc `.agent-bridge/` ở workspace. Khi viết JSON bằng Windows PowerShell 5.1, `Set-Content -Encoding UTF8` có BOM và script vẫn đọc được. Nội dung JSON dùng file để tránh lỗi quoting. Các file JSON đầu vào có thể đặt trong `.agent-bridge/artifacts/`.

## Task và checkpoint

Tạo `task-input.json`:

```json
{
  "id": "fix-empty-input",
  "title": "Xử lý đầu vào rỗng",
  "objective": "Trả danh sách rỗng khi input rỗng, giữ thứ tự với input hợp lệ.",
  "criteria": [
    {"id": "AC1", "text": "Input rỗng trả [] thay vì lỗi."},
    {"id": "AC2", "text": "Input hợp lệ giữ thứ tự kết quả."}
  ],
  "scope": ["src/parser.py", "tests/test_parser.py"],
  "paths": ["src/parser.py", "tests/test_parser.py"]
}
```

```powershell
python $bridgeMemory --workspace $bridgeWorkspace start --file task-input.json
python $bridgeMemory --workspace $bridgeWorkspace brief --task fix-empty-input --budget 12000
```

`paths` là file chính xác cần bao phủ bằng bằng chứng (có thể chưa tồn tại khi tạo task). Bao gồm code, test, cấu hình và dependency file liên quan. Không dùng glob hay directory ở `paths`; `scope` có thể là directory để giao phạm vi. Trước khi review cuối, thêm mọi file mới trong diff vào paths. Script không tự suy ra toàn bộ phụ thuộc của repo.

Patch `checkpoint.json`:

```json
{
  "stage": "implementing",
  "job_id": "<UUID nhận từ codex_ask>",
  "attempt": 0,
  "summary": "Đã xác định parser và hai tiêu chí, Codex đang sửa.",
  "next_action": "Poll codex_result bằng job_id đã lưu.",
  "blockers": []
}
```

```powershell
python $bridgeMemory --workspace $bridgeWorkspace update --task fix-empty-input --expected-revision 1 --file checkpoint.json
```

Nhận revision mới từ output. Patch được phép: `stage`, `attempt`, `job_id` (UUID/null), `summary`, `next_action`, `blockers`, `paths`. Stage: `ready`, `implementing`, `testing`, `reviewing`, `fixing`, `needs-input`; `complete` chỉ qua `finish`. Objective/criteria/scope bất biến cho task; khi người dùng đổi mục tiêu, tạo task mới có tham chiếu task cũ.

## Facts bền vững

`facts.json`:

```json
[
  {"id":"parser-entry","kind":"observed","text":"parse_rows nằm trong src/parser.py; test ở tests/test_parser.py.","sources":["src/parser.py","tests/test_parser.py"]},
  {"id":"keep-order","kind":"decision","text":"Người dùng yêu cầu giữ thứ tự input, không sort kết quả.","sources":["spec.md"]}
]
```

```powershell
python $bridgeMemory --workspace $bridgeWorkspace remember --expected-revision 0 --file facts.json
```

Project revision riêng với task revision. `brief` trả project_revision hiện tại. Fact ID trùng được thay thế; sources được băm tại lúc ghi. Chỉ cập nhật observed sau khi đọc lại nguồn. Với quyết định, sources trỏ vào spec/decision record đã lưu. Đổi file làm fact stale; không tự refresh fingerprint để che stale.

## Chạy kiểm chứng thật

```powershell
python $bridgeMemory --workspace $bridgeWorkspace run --task fix-empty-input --label regression --paths src/parser.py tests/test_parser.py --timeout 120 -- python -m unittest discover -s tests -v
```

Lệnh sau `--` là argv thực, `shell=False`, cwd là workspace. Chạy file executable trực tiếp; nếu cần một test script thì truyền interpreter và đường dẫn. Runner không tự thực thi command được lưu trong fact. Dừng cây tiến trình khi timeout/đóng runner; giới hạn output 8 MiB. `run` trả code 2 nếu test fail, timeout, không chạy được hoặc file bị đổi trong lúc test. Kết quả check vẫn được lưu để chẩn đoán.

JSON chứa check ID, command, exit code, failure, stable, snapshot và đường dẫn stdout/stderr. Đọc phần log cần thiết, không paste toàn log vào brief. Log có thể chứa dữ liệu dự án; agent phải chọn test phù hợp và tránh command in secret.

## Hai review và hoàn tất

Lưu phản hồi Codex gốc vào `.agent-bridge/artifacts/reviewer-response.json`, ghi review chuẩn hóa theo [verification](../../antigravity-codex-verifier/references/verification.md). Antigravity viết báo cáo kiểm tra riêng làm source_artifact thứ hai.

```powershell
python $bridgeMemory --workspace $bridgeWorkspace review --task fix-empty-input --file codex-review.json
python $bridgeMemory --workspace $bridgeWorkspace review --task fix-empty-input --file antigravity-review.json
python $bridgeMemory --workspace $bridgeWorkspace finish --task fix-empty-input --expected-revision 2
```

`finish` trả code 2 và danh sách issues nếu chưa đủ bằng chứng; không đổi stage. Gate yêu cầu cả hai actor pass, đầy đủ tiêu chí, check đã thực thi thành công, snapshot ổn định, nguồn/log/review response chưa đổi, bao phủ paths và không còn blocker. Gate không xác thực danh tính model, ngữ nghĩa test hay phát hiện phụ thuộc không khai báo; agent vẫn phải đánh giá.

Sau fix, tạo check/review mới. Review mới của cùng actor thay cho review hiện tại; source artifacts cũ vẫn lưu. Không sửa file check JSON để làm pass.

`brief --out .agent-bridge/artifacts/brief.json` lưu brief. Nếu `omitted.task_detail=true`, đọc task_file để lấy phần tiêu chí/phạm vi bị lược trước khi thực hiện. `omitted.facts/checks` cho biết số mục đã bỏ để giữ budget. Không cắt JSON thô.

Brief ưu tiên facts có chung file nguồn với task hoặc khớp từ khóa mục tiêu. Dùng thêm `--query "parser empty input"` để chọn ngữ cảnh cho một bước cụ thể; các mục ít liên quan bị lược trước khi vượt budget.
