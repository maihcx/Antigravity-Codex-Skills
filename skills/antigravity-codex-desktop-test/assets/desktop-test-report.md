# Desktop test: <task-id> / <run-id>

- Thời gian bắt đầu/kết thúc và timezone:
- Người/phiên quan sát; MCP job ID nếu có:
- Workspace và tiêu chí gốc:
- App, executable/package, SHA-256 nếu đọc được:
- Build command/kết quả và cách xác định tiến trình đang chạy đúng build:
- Commit, thay đổi chưa commit và source/fixture fingerprint liên quan:
- App/window được discovery trả về; dữ liệu thử (không chứa secret):
- Công cụ đã chọn: cua.ai / Computer Use; đường dẫn skill, transport CLI/MCP/runtime host và phiên bản đọc được:
- Capability trong phiên test: chưa kiểm tra / CLI hoặc tool OK / discovery OK / state OK / lỗi cụ thể:
- Kết quả probe cua.ai và lý do fallback Computer Use nếu có:
- Run trước và lý do chạy lại:

## Ca kiểm thử

| Case | Tiêu chí | Tiền điều kiện | Thao tác dự kiến | Expected | Actual đã quan sát | Status | Evidence |
|---|---|---|---|---|---|---|---|
| GUI-01 | AC1 | Điền trước khi chạy | Điền trước khi chạy | Điền trước khi chạy | Chưa chạy | NOT_RUN | Chưa có |

Status: `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN`. Thêm hàng theo mục tiêu, không đánh dấu trước kết quả.

## Nhật ký quan sát cần thiết

| Case/bước | Thời gian | Tool call | App/window | Snapshot/screenshot ID hoặc file thật | Kết quả quan sát |
|---|---|---|---|---|---|
| Chưa chạy | | | | | |

Ảnh trong tool result chỉ có giá trị ở phiên đọc được nó. Ghi rõ ảnh nào đã xuất thành artifact, đường dẫn và hash nếu có; ảnh nào chưa xuất, reviewer nào thực sự xem được. Không điền đường dẫn ảnh phỏng đoán.

## Findings và kiểm thử lại

Mỗi finding: ID, mức ảnh hưởng, bước tái hiện, expected/actual, evidence, giả thuyết nguyên nhân (nếu có), phạm vi fix, writer/job và run kiểm thử lại. Giữ report lỗi gốc.

## Đối soát

- Antigravity: kết luận, tiêu chí/artifact đã đọc, phần chưa xác minh.
- Codex review mới: job ID, kết luận, tiêu chí/artifact đã đọc, giới hạn.
- Command tests riêng: argv/log/exit code và check IDs nếu có; không coi chúng là GUI evidence.
- GUI verdict: NOT_RUN (cập nhật khi đủ bằng chứng).
- Memory `finish`: chưa chạy / pass / từ chối (lý do). Gate này không tự kiểm chứng GUI.
- Blocker, phần còn lại và next action:
