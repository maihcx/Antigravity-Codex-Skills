---
name: antigravity-codex-verifier
description: Kiểm chứng thay đổi do Codex thực hiện qua Antigravity-Codex-MCP bằng test có thực thi, review mới từ Codex và đối soát tiêu chí; xử lý vòng fix khi có lỗi. Dùng trong giai đoạn xác minh của quy trình phối hợp hoặc khi yêu cầu kiểm tra chéo Antigravity và Codex.
---

# Kiểm chứng và đối soát

Đọc task và brief từ memory skill. Lấy tiêu chí chấp nhận gốc; không nới tiêu chí để test pass. Antigravity chịu trách nhiệm quyết định hoàn tất. Không khởi động lại orchestrator nếu đang là worker.

Tiêu chí hành vi desktop dùng [antigravity-codex-desktop-test](../antigravity-codex-desktop-test/SKILL.md): kiểm tra capability trong phiên thực thi, chạy trên cửa sổ thật, đọc expected/actual, build identity và artifact. Tách kết quả GUI khỏi command checks. Reviewer không nhìn được ảnh phải ghi phần chưa xác minh; review report không tự chứng minh hành vi đã xảy ra. Memory `finish` chưa có gate GUI, nên vẫn phải kiểm tra report desktop và không dùng lệnh rỗng/đọc report làm check GUI.

1. So diff thực tế với mục tiêu và phạm vi; phân biệt thay đổi có sẵn của người dùng. Kiểm tra edge case, lỗi đầu vào và luồng thất bại có liên quan. Tạo test tái hiện hành vi cho thay đổi logic/bug; test phải quan sát kết quả, không chỉ so chuỗi hoặc bắt chước cách implement. Ưu tiên bộ test dự án hiện có.
2. Với bug, chứng minh test fail trên phiên bản lỗi bằng fixture/bản gốc tách biệt khi khả thi. Không reset hoặc xóa thay đổi người dùng để tạo RED. Nếu không có bản gốc chạy được, ghi rõ chưa có bằng chứng RED.
3. Chạy lệnh check bằng memory runner. `--paths` bao gồm code, test, cấu hình và dependency file ảnh hưởng; snapshot phải bao phủ mọi file trong tiêu chí và diff cuối. Runner không chạy lệnh từ bộ nhớ tự động: agent phải chọn và duyệt argv. Log exit code, timeout, snapshot và đường dẫn output. `exit_code=0` chỉ chứng minh lệnh thành công, cần đọc assertions/log để đánh giá.
4. Gọi một job Codex review mới với `sandbox=read-only` theo [review contract](../antigravity-codex-orchestrator/references/handoff.md). Không coi worker tự tuyên bố đã đúng là review độc lập. Đây là một lượt model mới, không phải đảm bảo hai model khác nhau.
5. Đọc và đối chiếu review với bằng chứng thực tế. Lưu review của Codex và review của Antigravity riêng, liên kết tới cùng tiêu chí/check/file snapshot. Findings về lỗi chức năng hoặc tiêu chí chưa đạt phải được sửa hoặc được người dùng thay đổi yêu cầu rõ ràng. Không resolve chỉ vì hai bên thống nhất.
6. Sau mỗi fix, bằng chứng cũ không còn giá trị cho file đã đổi. Chạy lại check bị ảnh hưởng; nếu thay đổi rủi ro mới thì mở rộng kiểm thử tương ứng. Review lại snapshot cuối. Thử hoàn tất qua `finish`; nếu gate từ chối, đọc nguyên nhân và xử lý hoặc báo unresolved.

Mỗi vòng ghi: failure cụ thể → giả thuyết → diff sửa → lệnh kiểm chứng → review. Đọc [references/verification.md](references/verification.md) khi cần mẫu báo cáo hoặc phân xử bất đồng. Không lặp sửa vô hạn: áp dụng giới hạn vòng và điểm dừng của orchestrator.
