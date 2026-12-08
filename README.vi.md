# Antigravity–Codex: điều phối, kiểm chứng, bộ nhớ và test desktop

[English](README.md)

Các bản phát hành được đóng gói thành ZIP có tên theo version và alias `latest`; quy trình release kiểm tra package trên Linux, Windows và macOS trước khi tạo GitHub Release.

Bộ skill dùng cầu nối **Antigravity-Codex-MCP** (`chatgpt_codex`) đã cài. Nó bổ sung quy trình làm việc cho agent, không thay thế hoặc cài lại MCP.

| Skill | Vai trò |
|---|---|
| `antigravity-codex-orchestrator` | Nhận yêu cầu lập trình, giao Codex thực hiện, theo dõi job và lặp sửa theo finding. |
| `antigravity-codex-verifier` | Thiết kế/chạy test, nhận một lượt review mới từ Codex và đối chiếu tiêu chí. |
| `antigravity-codex-memory` | Chia sẻ checkpoint, quyết định và bằng chứng trong workspace; tạo brief gọn, phát hiện dữ liệu stale. |
| `antigravity-codex-desktop-test` | Test GUI Windows, ưu tiên skill cua.ai đã cài và fallback Computer Use; ghi expected/actual, bằng chứng và kiểm thử lại sau fix. |

## Cài đặt

Giải nén ZIP, mở terminal trong thư mục này:

```powershell
.\Install-Skills.cmd
```

Yêu cầu Python 3.10+. Lệnh cài cả bốn skill vào Antigravity App (`~/.gemini/config/skills`) và Codex (`~/.codex/skills`), thêm rule định tuyến ở `~/.gemini/config/rules/antigravity-codex-routing.md`. Giữ các skill/rule khác và không sửa đăng nhập hay cấu hình MCP. Không cần quyền quản trị.

Chỉ bổ sung skill test desktop vào hai agent, giữ nguyên routing hiện tại:

```powershell
.\Install-Skills.ps1 -Skill antigravity-codex-desktop-test -NoRouting
```

`-Skill` có thể chọn một hoặc nhiều tên skill qua PowerShell hoặc lặp `--skill` với `install_skills.py`; không truyền thì cài cả bộ. Bản cài riêng dùng trực tiếp trong phiên có cua.ai hoặc Computer Use, không cần cài các skill workflow khác.

Mở lại Antigravity hoặc nạp lại skills/rules sau cài. Chọn một thư mục dự án làm workspace khi giao việc. Nếu dùng Antigravity IDE/đường dẫn skill khác, truyền `-AntigravityDir <skills dir> -RulesDir <rules dir>`. Có thể chỉ định `-PythonPath <python.exe>`.

Không muốn định tuyến mặc định: cài với `-NoRouting` rồi gọi skill bằng tên. Nếu rule đã được cài từ trước, `-NoRouting` giữ nguyên rule hiện có; muốn ngừng định tuyến thì xóa riêng `antigravity-codex-routing.md` và nạp lại rules.

```text
Dùng antigravity-codex-orchestrator để sửa lỗi này. Hãy giao Codex thực hiện,
viết và chạy test, nhờ một lượt Codex mới review, đối soát rồi fix nếu cần.
Lưu checkpoint và chỉ những context cần thiết để phiên sau tiếp tục.
```

## Cách hoạt động

1. Antigravity khôi phục brief/task hoặc tạo tiêu chí chấp nhận mới.
2. Antigravity gọi `codex_ask`, lưu job ID và poll `codex_result`. Codex là writer sửa sản phẩm.
3. Antigravity đọc diff, bổ sung test có ý nghĩa và chạy bằng memory runner.
4. Một job Codex mới review độc lập code/test/bằng chứng với quyền chỉ đọc.
5. Nếu có finding, giao fix có phạm vi, chạy lại và review lại. Tối đa ba vòng cho một đợt; dừng và báo checkpoint nếu không có tiến triển hoặc thiếu điều kiện.
6. Hoàn tất khi check đã chạy thành công, cả hai review pass và fingerprint vẫn khớp. Hai model đồng ý không thay thế test thực tế.

Chỉ một bên sửa code tại một thời điểm. Worker prompt có `BRIDGE_ROLE=executor/reviewer` để không tự gọi lại chính quy trình.

## Bộ nhớ

Mỗi workspace có `.agent-bridge/`: task JSON, fact có nguồn, check/review JSON và log artifact. Các job Codex là phiên tạm; chúng đọc file chung theo brief, không chia sẻ hidden chat hay token state. Mặc định brief tối đa khoảng 12.000 ký tự, không phải ngân sách token chính xác.

Script `antigravity-codex-memory/scripts/bridge_memory.py` cung cấp init/start/update/remember/brief/run/review/finish. Đọc schema và ví dụ trong skill memory. Nó từ chối revision cũ, đường dẫn ngoài workspace, bằng chứng thiếu/stale, log bị đổi và hoàn tất khi chưa đủ hai review. Bằng chứng chỉ bao phủ file được khai báo; agent vẫn phải lựa chọn phạm vi phụ thuộc và kiểm tra ngữ nghĩa test.

Không lưu secret hoặc toàn transcript vào memory. Không tự commit thư mục memory. Toàn bộ bộ nhớ nằm trong dự án, không được đóng gói hoặc gửi lên dịch vụ lưu trữ chung.

## Kiểm thử desktop: ưu tiên cua.ai, fallback Computer Use

```text
Dùng $antigravity-codex-desktop-test để test desktop ứng dụng <app> tại <workspace>.
Kiểm tra các luồng <danh sách>, ưu tiên skill cua.ai đã cài (thường là cua-driver),
fallback Computer Use nếu không khả dụng; lưu backend, expected/actual, build
identity và bằng chứng. Giao Codex sửa các lỗi trong phạm vi rồi chạy lại ca bị ảnh hưởng.
```

Skill đọc skill cua.ai đã cài và probe CLI/MCP ngay trong phiên thực hiện test. Nếu thiếu skill/runtime cua.ai hoặc không kết nối được, nó ghi lý do rồi fallback sang Computer Use theo hướng dẫn host. Nhánh cua.ai không yêu cầu `node_repl` hay `@oai/sky`; nhánh Computer Use chỉ dùng chúng khi host hướng dẫn. Sau khi chọn đúng cửa sổ từ discovery, thực hiện theo quy tắc quan sát/thao tác/kiểm chứng của công cụ đó. Không chuyển công cụ để né từ chối quyền hoặc yêu cầu xác nhận.

Báo cáo/ảnh thật (khi xuất được artifact) lưu ở `.agent-bridge/desktop/<task-id>/<run-id>/`; mẫu report có sẵn trong skill. Ghi công cụ đã chọn, transport/phiên bản, kết quả capability và lý do fallback nếu có. Bộ skill này không cài cua.ai, Computer Use hoặc cấp quyền desktop.

MCP hiện tạo phiên Codex CLI tạm và chỉ đọc context chat. Nó không gửi lệnh vào cửa sổ chat này; desktop tool của một chat không tự có trong worker. Worker CLI vẫn test được nếu CLI/MCP cua.ai của nó truy cập đúng desktop. Nếu cả cua.ai và Computer Use không khả dụng, trả `BLOCKED` và handoff gọn để tiếp tục trong phiên có công cụ phù hợp. Không mô phỏng thao tác bằng lời và không điều khiển UI Codex để gửi prompt.

Các ca có `PASS/FAIL/BLOCKED/NOT_RUN`, liên kết tiêu chí và build; sau fix cần build/chạy lại đúng bản và giữ report lỗi gốc. Command tests và review được báo riêng. Gate `finish` hiện chưa hiểu bằng chứng GUI: gate pass không tự chứng minh GUI pass, task chỉ có GUI có thể chưa đủ điều kiện gate. Không tạo check rỗng/đọc report để giả kiểm thử desktop.

## Gỡ bộ skill

Xóa riêng các thư mục skill đã cài ở hai agent, cùng file rule `antigravity-codex-routing.md` nếu đã cài rule, rồi nạp lại. Dữ liệu `.agent-bridge/` và MCP `chatgpt_codex` được giữ. Nếu dùng Skills Manager để import bộ này, undeploy/remove bằng Skills Manager thay vì sửa deployment thủ công.

## Giới hạn

Skill cần được agent chọn và tuân theo, không phải daemon chạy nền. Cổng `finish` kiểm tra liên kết bằng chứng và fingerprint; nó không xác thực danh tính reviewer hay tự chứng minh ứng dụng đúng. Với UI/tài liệu không kiểm chứng đầy đủ được, lưu trạng thái chưa xác minh và báo rõ thay vì tạo test giả.
