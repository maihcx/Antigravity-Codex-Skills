---
name: antigravity-codex-orchestrator
description: Điều phối yêu cầu sửa lỗi, triển khai, refactor hoặc kiểm thử từ Antigravity sang Codex qua MCP chatgpt_codex, rồi đối soát và lặp sửa với bộ nhớ chung. Dùng khi người dùng muốn Antigravity giao việc cho ChatGPT/Codex hoặc tiếp tục quy trình phối hợp này.
---

# Antigravity điều phối, Codex thực hiện

Dùng MCP `chatgpt_codex` đã cài. Bộ skill không phải dịch vụ chạy nền: agent phải thực hiện các bước và đọc kết quả công cụ. Giữ nguyên mục tiêu và quyền đã được người dùng cấp.

Nếu prompt có `BRIDGE_ROLE=executor` hoặc `BRIDGE_ROLE=reviewer`, bạn là worker: thực hiện vai trò đó, không gọi lại orchestrator hay giao tiếp vòng lặp với chính mình. Không cần tạo subagent hoặc nhiều worker song song cho quy trình này.

Với kiểm thử GUI Windows, đọc [antigravity-codex-desktop-test](../antigravity-codex-desktop-test/SKILL.md) trước khi giao việc. Ưu tiên skill cua.ai đã cài (thường là `cua-driver`), fallback Computer Use nếu cua.ai không khả dụng; kiểm tra capability trong chính phiên thao tác. Worker CLI dùng được cua.ai nếu có CLI/MCP truy cập desktop, nhưng không kế thừa tool của chat này. Theo nhánh capability/handoff của skill đó, lưu backend/lý do fallback và report GUI riêng; không coi build/unit test hoặc review đồng ý là đã test cửa sổ thật.

## Khởi động và tiếp tục

1. Gọi `codex_status`; dùng tên công cụ thực tế của client, có thể có tiền tố server. Nếu thiếu server, báo cách chạy `Install.cmd` của Antigravity-Codex-MCP. Không giả lập kết quả Codex.
2. Xác định workspace tuyệt đối, đọc các chỉ dẫn dự án áp dụng và trạng thái thay đổi hiện có. Dùng knowledge graph hiện có khi phù hợp; không buộc xây graph mới cho tác vụ nhỏ.
3. Đọc skill anh em [antigravity-codex-memory](../antigravity-codex-memory/SKILL.md). Dùng `bridge_memory.py` để mở task hiện có hoặc tạo task với mục tiêu, tiêu chí có ID, phạm vi file và lệnh kiểm chứng dự kiến. Không viết lại kế hoạch đã được chấp thuận.
4. Lấy `brief` tối đa khoảng 12.000 ký tự. Chỉ đọc lại các file/mục bị đánh dấu stale hoặc còn thiếu. Lưu job ID và bước tiếp theo trước khi chờ lâu hoặc chuyển phiên.

## Giao việc

Chỉ có một agent sửa code tại một thời điểm. Antigravity giữ task state; Codex sửa các file đã giao. Phân biệt sửa code sản phẩm và viết test: mỗi giai đoạn vẫn chỉ có một người ghi.

Gửi một `codex_ask` với workspace rõ ràng và prompt theo [references/handoff.md](references/handoff.md). Bao gồm `BRIDGE_ROLE=executor`, mục tiêu, tiêu chí chấp nhận, phạm vi, brief, đường dẫn chỉ dẫn dự án và các điều đã kiểm chứng. Mặc định `context_from_chat=false`; chỉ lấy chat khi một quyết định cần thiết chưa được lưu vào bộ nhớ. `sandbox=workspace-write` cho thay đổi được yêu cầu, `read-only` cho tư vấn/review.

Lưu `job_id` ngay khi nhận. Nếu `queued/running`, gọi `codex_result` với ID đó; không gửi lại yêu cầu. Với `failed/timed_out/cancelled/interrupted`, đọc lỗi và diff trước khi quyết định tiếp; có thể đã sửa một phần. Khi resume, kiểm tra job cũ trước khi tạo job khác. Kiểm tra thay đổi thực tế; lời tóm tắt của worker là một báo cáo cần xác minh.

## Viết test, đối soát và sửa

Đọc [antigravity-codex-verifier](../antigravity-codex-verifier/SKILL.md). Antigravity kiểm tra diff và thiết kế test từ tiêu chí, chạy test qua memory runner để có exit code và snapshot file. Với bug, ưu tiên test tái hiện được lỗi cũ rồi pass sau sửa; với UI/tài liệu, dùng kiểm chứng phù hợp và mô tả phần chưa thể tự động hóa. Không viết test rỗng chỉ để có một test.

Sau kiểm thử, gọi Codex bằng **một job review mới**, `BRIDGE_ROLE=reviewer`, `sandbox=read-only`. Cung cấp mục tiêu, tiêu chí, diff/file cần đọc và đường dẫn bằng chứng; yêu cầu tự kiểm tra nội dung, chỗ thiếu và khả năng test cho kết quả dương tính giả. Hai bên đồng ý không thay thế kết quả chạy thực tế.

Nếu có lỗi, gửi một fix job giới hạn theo finding. Sau sửa, chạy lại kiểm chứng bị ảnh hưởng và review phiên bản mới. Dùng tối đa 3 vòng sửa cho một đợt; dừng sớm khi cùng lỗi lặp lại hai lần mà không có bằng chứng tiến triển, cần quyền ngoài phạm vi, thiếu thông tin thiết yếu hoặc môi trường không thể kiểm chứng. Lưu checkpoint và báo phần còn thiếu; không đánh dấu complete chỉ vì hết vòng.

Chỉ hoàn tất khi bằng chứng còn khớp file hiện tại, test/check có exit code 0, cả review Antigravity và Codex đều pass, bao phủ mọi tiêu chí và không còn finding bắt buộc. Nếu có tiêu chí GUI, cần thêm report desktop đủ quan sát trên đúng build; thiếu capability là blocker. `bridge_memory.py finish` kiểm tra các điều kiện bằng chứng đã ghi; nó không tự chứng minh đúng ngữ nghĩa của chương trình hoặc kiểm chứng GUI. Task chỉ có GUI có thể chưa đủ điều kiện gate command; không tạo command check giả để vượt gate. Báo thay đổi, kiểm chứng, hạn chế và đường dẫn task. Trước khi trả lời, lưu quyết định tái sử dụng và bước tiếp theo ngắn gọn.
