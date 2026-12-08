# Bàn giao kiểm thử desktop

Bridge hiện có dùng job CLI tạm và không có công cụ gửi prompt vào chat desktop. Không hứa “gọi cửa sổ này” chỉ vì đọc được lịch sử chat. Một skill không bổ sung công cụ hay quyền Computer Use cho worker.

## Khi gọi MCP

Chọn workspace, scope và sandbox theo quyền cần cho code/report. Sandbox filesystem không xác định quyền desktop; phải kiểm tra tool thực có trong phiên. Khi dùng `codex_ask`, chỉ gửi một lần, lưu job ID rồi poll `codex_result` như workflow hiện có.

```text
BRIDGE_ROLE=executor
EXECUTION_MODE=desktop-test
Workspace: <absolute workspace>; task: <id>
Use antigravity-codex-desktop-test from <actual skill path>.
App/build: <path and identity>; criteria: <IDs and expected behavior>.
Test data: <fixture>; authorized operations: <scope>.
Report: <absolute .agent-bridge/desktop/task/run/report.md>.
First inspect your available tools and the host Computer Use skill. Probe the
documented runtime in this session. Do not assume the sender's desktop tools exist here.
If tools/helper/window are unavailable, return BLOCKED with the exact missing
capability and a compact desktop handoff. Do not claim GUI pass from command tests.
If capable, run the requested cases against the selected real window, recording
observations and evidence. Do not dispatch another agent or edit product code.
Return report path, build identity, case results, findings and next action.
```

Worker có thể viết report nếu được phép. Khi `read-only`, trả nội dung checkpoint/báo cáo để Antigravity ghi. Không yêu cầu worker tự sửa cấu hình sandbox hay cài plugin để lấy quyền.

## Khi thiếu runtime ở worker

Antigravity lưu `.agent-bridge/desktop/<task-id>/handoff.md` gồm:

- Mục tiêu, ID tiêu chí và ca cần chạy; app/build/fixture hiện tại.
- Giới hạn thao tác, lỗi capability đã nhận, bước đã thực hiện và phần chưa chạy.
- Đường dẫn skill, report đích và các artifact cần đọc; không chép lịch sử dài.
- Prompt sẵn để người dùng mở trong chat Codex có Computer Use.

```text
Dùng $antigravity-codex-desktop-test để tiếp tục test desktop.
Workspace: <absolute path>.
Đọc handoff: <absolute path> và các chỉ dẫn dự án áp dụng.
Kiểm tra Computer Use trong chính phiên này, rồi chạy các ca chưa xác minh,
lưu report và checkpoint tại đường dẫn handoff. Giữ nguyên tiêu chí và scope.
```

Không tự động mở/tạo chat, gửi prompt vào chat khác hay điều khiển UI Codex để vượt capability thiếu. Nếu host có cơ chế gửi chat được hỗ trợ và người dùng đã cho phép, có thể dùng đúng cơ chế đó; vẫn xác minh runtime ở phiên đích. Việc người dùng chọn chat có Computer Use là điều kiện tiếp tục khi chưa có đường gửi tự động được hỗ trợ.

## Review sau kiểm thử

Gọi job review mới theo verifier với report/build/source snapshot tương ứng. Yêu cầu nêu rõ phần đã trực tiếp kiểm tra, phần dựa vào báo cáo observer và phần chưa đọc được artifact. Review ảnh tĩnh không xác minh thao tác, persistence hay kết quả mạng chưa được chụp/quan sát. Findings chưa có bằng chứng chỉ là nghi vấn cần kiểm lại.

Context chia sẻ giữ ngắn: build identity, ca `FAIL/BLOCKED`, đường dẫn report/ảnh thật, nguồn fingerprint, next action. Nếu build, code, fixture hoặc expected đổi, đánh dấu run cũ chỉ còn là lịch sử và lập run mới.
