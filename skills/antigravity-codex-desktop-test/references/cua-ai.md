# Kiểm thử qua skill cua.ai đã cài

Đọc khi chọn nhánh cua.ai. Dùng `SKILL.md` của cua.ai trong môi trường thực thi, thường mang tên `cua-driver`, làm nguồn cho API và quy tắc thao tác. Không cài cua.ai hay nâng cấp daemon chỉ để chạy test này. Không sao chép API `@oai/sky` sang nhánh cua.ai.

## Kiểm tra khả dụng

- Đọc tài liệu runtime và hướng dẫn nền tảng mà skill cua.ai tham chiếu. Với `cua-driver`, kiểm tra CLI bằng `--version`, `status` và khi cần `doctor`/`describe <tool>`; nếu có MCP kết nối sẵn thì khám phá schema qua công cụ của kết nối đó. Không coi lỗi tìm CLI là thiếu cua.ai nếu MCP vẫn hoạt động.
- Theo transport được skill hướng dẫn: CLI khi shell khả dụng, hoặc MCP đã kết nối. Không khởi chạy một MCP server riêng rồi giả định đã có client kết nối vào nó. Giữ daemon/profile đang được host quản lý.
- Discovery bằng `list_apps`/`list_windows`, chọn chính xác app/window, rồi dùng `get_window_state` theo schema thực có. CLI version hoặc discovery thành công chưa chứng minh đã đọc được cửa sổ cần test.
- Nếu thiếu skill, không có transport dùng được hoặc runtime không phản hồi sau khôi phục có giới hạn, ghi lỗi và chuyển sang Computer Use theo `SKILL.md` của desktop-test. Nếu bị từ chối quyền hoặc cần người dùng xác nhận, giữ blocker/yêu cầu xác nhận đó; không chuyển backend để vượt giới hạn. Không tìm thấy cửa sổ đích thì kiểm tra app/build, không tự kết luận cua.ai chưa cài.

## Thao tác và bằng chứng

Làm theo vòng quan sát/thao tác/kiểm chứng của skill cua.ai hiện có. Với `cua-driver`:

- Gắn đúng process/window mà discovery trả về cho thao tác. Dùng `element_token` gắn snapshot, không đoán chỉ số hay tái dùng token đã bị invalidated. Dùng tọa độ chỉ khi ảnh mới của đúng target đủ để xác định điểm.
- Dùng `run_steps` kèm `observe` cho các bước đã biết, dừng khi lỗi đầu tiên và đọc kết quả. Chỉ tiếp tục khi state đủ rõ; với modal hoặc kết quả chưa xác định, quan sát lại trước khi gửi input tiếp. Kiểm chứng expected tại mốc thay đổi có ý nghĩa và cuối ca.
- Một run CLI nhiều lệnh dùng cùng một session label rõ ràng trên các tool có tham số session. Session không tách focus/keyboard hay tự cấp quyền. Kết thúc session của run theo hướng dẫn; không stop daemon chung.
- Lưu backend `cua.ai`, đường dẫn skill, transport CLI/MCP, phiên bản đọc được, kết quả capability, target, snapshot/tool-call và artifact thật. Lỗi helper, `unverifiable` hay exit code thành công chưa chứng minh GUI pass.

Nếu đổi sang Computer Use giữa đợt test, dừng controller cua.ai, lưu bước cuối và lý do chuyển, rồi tạo run mới. Xác minh đúng app/build và tiền điều kiện bằng discovery/state của Computer Use; không chuyển token, window handle hoặc kết luận chưa quan sát từ backend cũ sang backend mới.
