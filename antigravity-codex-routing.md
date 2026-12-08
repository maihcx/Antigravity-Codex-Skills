---
description: 'Route coding to the Antigravity-Codex MCP workflow and Windows desktop testing to cua.ai when installed, with Computer Use fallback and shared evidence.'
applyTo: '**'
---

# Antigravity → Codex

Với yêu cầu test desktop Windows, tái hiện lỗi GUI hoặc kiểm tra hồi quy trên cửa sổ thật, chọn `antigravity-codex-desktop-test` trước. Ưu tiên skill cua.ai đã cài (thường là `cua-driver`); nếu không khả dụng thì fallback Computer Use và ghi lý do. Kiểm tra runtime trong chính phiên thao tác, không suy ra job CLI MCP kế thừa desktop tool. Nếu cả hai backend không khả dụng, giữ handoff và báo `BLOCKED`; không tự gửi prompt qua UI Codex. Khi cần sửa code thì dùng orchestrator, sau sửa quay lại test GUI đúng build.

Với yêu cầu lập trình, sửa lỗi, refactor hoặc kiểm thử, mặc định dùng skill `antigravity-codex-orchestrator`: Antigravity điều phối, Codex thực hiện qua MCP `chatgpt_codex`, rồi viết/chạy kiểm chứng và gọi một review Codex mới. Người dùng yêu cầu cách khác thì ưu tiên yêu cầu đó. Không áp dụng cho hỏi đáp thông thường hoặc việc không cần xử lý code.

Khôi phục brief/checkpoint `.agent-bridge/` trước khi nghiên cứu lại. Giữ một writer sửa code, lưu job ID, poll job thay vì gửi trùng. Lặp sửa theo finding trong phạm vi, chỉ hoàn tất với bằng chứng còn hiệu lực; không xem hai model đồng ý là đủ.

Nếu prompt có `BRIDGE_ROLE=executor`/`BRIDGE_ROLE=reviewer`, làm đúng vai trò worker, không gọi orchestrator hoặc tạo vòng delegation mới. Khi MCP chưa sẵn sàng, báo tình trạng và giữ checkpoint; không tuyên bố đã liên hệ Codex.
