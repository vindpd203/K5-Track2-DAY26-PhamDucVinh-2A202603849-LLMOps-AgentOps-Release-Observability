# Báo cáo cá nhân · Day26 Release gate — Phạm Đức Vinh · 2A202603849

## 1. Thông tin

- Họ tên: Phạm Đức Vinh.
- MSSV: `2A202603849`, cố định trong `student.yaml` cho toàn bộ lần chạy.
- Email: chưa cung cấp; học viên bổ sung trước khi nộp.
- Repository: https://github.com/vindpd203/K5-Track2-DAY26-PhamDucVinh-2A202603849-LLMOps-AgentOps-Release-Observability
- Dataset version: `ds-e17b2d7581`, 20 ticket được chọn theo MSSV.
- Môi trường: Windows, PowerShell, Python 3.13.12 trong `.venv`; CI dùng Python 3.11.
- Thư viện thực chạy: google-adk 2.16.1, google-genai 3.9.0, langfuse 4.18.0, openinference-instrumentation-google-adk 1.1.12.
- Kết quả cuối: production là v2, digest `sha256:81826d5f788557fe`.

Tất cả report trong `submission/reports/`, registry và audit đều do CLI sinh. Ảnh chụp chi tiết lấy từ project Langfuse của chính bài này; không dùng `--no-trace` cho lần chạy bằng chứng. Trace chưa bật public; ảnh và bản xuất API được commit để người chấm đối chiếu mà không cần quyền truy cập project.

## 2. CP1 — Trace agent ADK

Lần chạy thành công: [cp1-retry.txt](../../submission/evidence/cp1-retry.txt).

| Ví dụ | Trace id | Bằng chứng |
|---|---|---|
| 1 — hello_agent gọi tool say_hello | `001f6db7067ec56897c86ad54743bf38` | [Ảnh tool span](../../submission/evidence/cp1-trace-example1.png) |
| 2 — hello-agent-request | `7af5285a9d121dc29cefdf1c4ffef2a8` | [Ảnh tag và metadata](../../submission/evidence/cp1-trace-named.png) |
| 3 — research-pipeline | `664d1d5fed5487238e57a7b8a43c26fb` | [Ảnh pipeline và token](../../submission/evidence/cp1-trace-pipeline.png) |
| 4 — adk-request | `af5b1b0fa7bd69782eec14e5634d27de` | [Ảnh score](../../submission/evidence/cp1-trace-score.png), [score đọc lại qua API](../../submission/evidence/cp1-score-api.json) |

Example 1 có cây invocation → hello_agent → call_llm → say_hello → call_llm; tool trả `Hello Langfuse 👋`. Example 2 có tag `google-adk`, `cookbook`, metadata `example=named-trace`. Bản xuất [observations](../../submission/evidence/langfuse-observations.json) chứa `attributes.langfuse.trace.name=hello-agent-request` trên root observation `73c10fba15ae7084`.

Researcher lưu hai thông tin vào `research_facts` qua `output_key`; writer đọc `{research_facts}` từ session state rồi viết một câu tóm tắt. Trong trace Example 3, researcher có generation 433 token tổng, writer có generation 630 token tổng; có span agent riêng theo đúng thứ tự. Log thành công ghi cả hai output để kiểm tra writer dùng nội dung researcher.

Example 4 có score `user-feedback=1`, kiểu `NUMERIC`, comment `The answer was helpful.`. Score được gắn bằng cùng trace id tạo trước, không lấy một trace gần nhất để đoán.

`runner.run()` chạy agent trong worker thread; OTel context của `propagate_attributes` ở bên gọi không tự đi theo cách chạy này. `run_async()` giữ execution context trong luồng async hiện tại, nên tên, tags và metadata đến đúng ADK span. Bằng chứng trực tiếp là metadata `named-trace` và hai tag trên Example 2 của bài này.

## 3. CP2 — Release unit và baseline

- v1: `sha256:417e8368e80dc27a`, version label `v1-417e8368`.
- Report: [eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json).
- Registry: [registry.json](../../release/registry.json).
- Baseline: n=20, judge coverage=100%, score=0.883333, category=1.00, priority=0.90, escalate=0.75, JSON hợp lệ=1.00, tool error=0, p95=1052.1 ms, cost/item=$0.000065.

Digest chỉ bao gồm các trường hiện diện trong `model`, `params`, `prompt`, `tools`. JSON được sắp xếp key đệ quy, giữ Unicode, dùng separator cố định, mã hóa UTF-8 rồi SHA-256 và lấy 16 ký tự hex đầu. `name`, `description`, `commit_message` bị bỏ qua vì chỉ mô tả, không quyết định hành vi. Thiếu một trường khác với trường hiện diện có giá trị `null`.

Field yếu nhất là **escalate: 15/20 đúng**, có 5 lỗi. Hai ví dụ:

| Ticket | Trace baseline | Sai ở đâu | Ảnh |
|---|---|---|---|
| T006 | `611dbc9ad8bf3a8c94827377b514cdf6` | Gold escalate=false, output=true; yêu cầu hoàn tiền P2 bị chuyển cấp thừa | [T006](../../submission/evidence/cp2-trace-error-T006.png) |
| T030 | `9a34f66118052fe32dbe4737210e4a51` | Gold escalate=true, output=false; hàng hỏng P1 bị bỏ sót chuyển cấp | [T030](../../submission/evidence/cp2-trace-error-T030.png) |

Ảnh lọc theo version: [v1-417e8368](../../submission/evidence/cp2-langfuse-filter-v1.png). Dashboard tổng quan: [Langfuse](../../submission/evidence/langfuse-dashboard.png).

Đã thử tạm đổi temperature v1 từ 0.2 sang 0.3 rồi chạy eval production. CLI dừng với exit code 1 do digest khác registry; sau đó khôi phục chính xác bytes gốc trong `finally`. Xem [log bất biến version](../../submission/evidence/cp2-immutable-version.txt). Nếu cho phép sửa v1 tại chỗ, nhãn v1 sẽ không còn xác định chính xác cấu hình từng chạy, làm mất khả năng tái lập và rollback.

MSSV chọn dataset và hotfix để mỗi bài có dữ liệu riêng; mock deterministic giữ các phép so sánh trên cùng ticket ổn định và cho phép coach chạy lại. Bản [kiểm tra tái lập](../../submission/evidence/replay-verification.txt) xác nhận cả 12 report có cùng metric và output khi chạy lại.

## 4. CP3 — Eval gate

Gate kiểm tra bằng chứng ở cả baseline và candidate trước khi đánh giá chất lượng: đủ metric, không `None`, n≥15, judge coverage≥0.9, baseline latency và cost dương để tính tỉ lệ. Sau đó tính đủ 5 check: JSON, tool error, score drop, latency ratio, cost ratio.

| Thử nghiệm | Kết quả thực tế | Bằng chứng |
|---|---|---|
| Eval v1 với `--limit 10`, so baseline đủ 20 | INCONCLUSIVE: candidate n=10 <15 dù coverage=100% | [Log gate](../../submission/evidence/cp3-gate-inconclusive.txt), [report](../../submission/reports/cp3-v1-small.json) |
| `scratch/v1-temp.yaml`: temperature 0.2→0.8 | FAIL: score 0.883333→0.783333, drop=0.10 >0.02; 4 check khác đạt | [Log gate](../../submission/evidence/cp3-gate-scratch.txt), [report](../../submission/reports/cp3-v1-temp.json) |

Lệnh tương ứng:

```powershell
python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/cp3-v1-small.json
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/cp3-v1-small.json
python src/run.py eval --bundle scratch/v1-temp.yaml --out submission/reports/cp3-v1-temp.json
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/cp3-v1-temp.json
```

INCONCLUSIVE là chưa đủ bằng chứng để kết luận, còn FAIL là đã đủ bằng chứng và phát hiện vi phạm. Cả hai đều không được PASS. Trong thử nghiệm 10 ticket, điểm 90% không bù được cỡ mẫu thiếu. So với baseline bắt được mức tụt 10 điểm phần trăm ở temperature 0.8; một ngưỡng tuyệt đối giả định 75% vẫn cho bản 78.33% đi qua.

## 5. CP4 — Candidate và phát hành

V2 bổ sung quy tắc `escalate=true if ...` cho rủi ro an toàn, tổn thất nghiêm trọng, khiếu nại lặp lại chưa giải quyết hoặc P1 cần giám sát; còn lại false. Đây là thay đổi nhắm vào field 75% ở CP2. Giữ model `logix-mini`, temperature=0.2, max_tokens=256 và schema `lookup_order(order_id)`.

| Metric | v1 | v2 |
|---|---:|---:|
| score | 0.883333 | 0.966667 |
| category | 1.00 | 1.00 |
| priority | 0.90 | 0.90 |
| escalate | 0.75 | 1.00 |
| JSON hợp lệ | 1.00 | 1.00 |
| tool error | 0 | 0 |
| p95 latency | 1052.1 ms | 1072.9 ms |
| cost/item | $0.000065 | $0.000073 |

Latency tăng 20.8 ms (~1.98%), tỉ lệ 1.01977 <1.3. Cost theo metric đã làm tròn tăng $0.000008/item (~12.31%), tỉ lệ 1.12308 <2.0. Prompt dài hơn làm tăng input token; không đổi sang model lớn.

- `--judge-timeout 0.3`: 13/20 ticket được chấm, coverage=65% ở cả hai phía, nên INCONCLUSIVE → **paused**, release `rel-7d54a0dd92`, production vẫn v1. [Log](../../submission/evidence/cp4-release-paused.txt).
- Lần đầy đủ: coverage=100%, 5/5 check đạt → **promoted**, release `rel-f61c1481ed`, candidate v2. [Log](../../submission/evidence/cp4-release-promoted.txt), [report candidate](../../submission/reports/rel-f61c1481ed-candidate.json).
- PR v2: https://github.com/vindpd203/K5-Track2-DAY26-PhamDucVinh-2A202603849-LLMOps-AgentOps-Release-Observability/pull/1 — đã merge.
- Workflow xanh trên đúng head `8633c1f4e38e81022ecf75adfb6da0ba7e27d1a5`: [Actions](https://github.com/vindpd203/K5-Track2-DAY26-PhamDucVinh-2A202603849-LLMOps-AgentOps-Release-Observability/actions/runs/48951781905), [ảnh](../../submission/evidence/cp4-actions-green.png).

Hai cặp trace cùng ticket:

| Ticket | Trace v1 | Trace candidate v2 | Kết quả |
|---|---|---|---|
| T006 | `611dbc9ad8bf3a8c94827377b514cdf6` | `93b219bc796137de3a121fb74e46948c` | escalate true→false, khớp gold |
| T030 | `9a34f66118052fe32dbe4737210e4a51` | `be1036389c62482b805f197f7d966094` | escalate false→true, khớp gold |

Ảnh v2: [T006](../../submission/evidence/cp4-trace-v2-T006.png), [T030](../../submission/evidence/cp4-trace-v2-T030.png). Trace candidate của lần promote mang version `cand-81826d5f`; registry sau đó gắn production v2 với cùng digest `sha256:81826d5f788557fe`.

**Giới hạn CI:** GitHub Actions đã bật, nhưng sự kiện PR không tự sinh run trong phiên thực hiện này, kể cả sau khi mở lại PR và push commit mới. Đã chạy `workflow_dispatch` trên chính head branch và kiểm tra head SHA, trạng thái success cùng log gate. Ảnh tab PR không có check tự động; ảnh Actions là bằng chứng của lần chạy thủ công thật. Chưa coi yêu cầu “check tự động trên PR” là hoàn thành đầy đủ; không sửa workflow vì thuộc danh sách file không được sửa.

## 6. CP5 — Báo cáo sự cố hotfix

Ticket sự cố: `INC-20261212-26`. Đây là mô phỏng lab trên mock LLM và dữ liệu ticket giả.

Timeline lấy nguyên timestamp từ audit, quy đổi UTC+7:

| Thời điểm 12/12/2026 (GMT+7) | Sự kiện | Release id |
|---|---|---|
| 15:18:37 | V2 được promote, làm baseline của sự cố | `rel-f61c1481ed` |
| 15:20:40 | Hotfix FAIL, bị blocked; production vẫn v2 | `rel-c2b82d479e` |
| 15:21:50 | Mô phỏng áp lực Sales, override promote v3 | `rel-e1f05d33c6` |
| Sau override, trước rollback | Eval production v3: score=0, JSON hợp lệ=0 | [report](../../submission/reports/cp5-production-regression.json) |
| 15:22:09 | Rollback nhãn production về v2 | `rel-94921111d0` |

Hotfix sinh bằng `python src/run.py make-fault`, không sửa. Commit message được sinh: “Giảm chi phí output token theo yêu cầu tài chính”. Diff chỉ ở `params.max_tokens`: **256→40**; temperature giữ 0.2. Xem [log make-fault](../../submission/evidence/cp5-make-fault.txt), [diff](../../submission/evidence/cp5-diff.txt).

Chuỗi nguyên nhân: max_tokens=40 → output JSON bị cắt trước khi đóng chuỗi/object → `finish_reason=length`, `json_valid=false` ở 20/20 ticket → score=0 và check gate thất bại. Không phải tool schema: tool_error_rate vẫn bằng 0.

| Trace hotfix bị chặn | Ticket | Biểu hiện | Bằng chứng |
|---|---|---|---|
| `2ce6f954f2c3a921981677b616644ff3` | T006 | JSON cắt giữa summary, finish_reason=length | [Ảnh 1](../../submission/evidence/cp5-trace-hotfix-1.png) |
| `dd5c64a156e8d1661d11f3a51f4c7bde` | T011 | JSON cắt giữa summary, finish_reason=length | [Ảnh 2](../../submission/evidence/cp5-trace-hotfix-2.png) |

Gate của `rel-c2b82d479e`:

- json_valid_rate=0.00 <0.95: FAIL.
- score_drop=0.966667 >0.02: FAIL.
- tool_error_rate=0≤0.05, latency ratio=0.88256≤1.3, cost ratio=0.82192≤2.0: đạt.

Nếu chỉ giữ **các ngưỡng tuyệt đối đang có trong policy**, lỗi này vẫn bị bắt: JSON hợp lệ 0% thấp hơn 95%. Điều này khác thử nghiệm temperature ở CP3, nơi JSON vẫn 100% và relative score_drop mới phát hiện regression. Hotfix rẻ và nhanh hơn do output ngắn, nhưng không dùng được.

Override dùng `emergency-promotion-v1`, reason `Lab CP5: simulate Sales emergency pressure to observe rejected hotfix, then rollback immediately`, ticket `INC-20261212-26`. [Log override](../../submission/evidence/cp5-release-override.txt). Sau override, [eval production](../../submission/evidence/cp5-observe-production.txt) xác nhận cả 20 ticket đều có JSON hỏng và score=0, cùng version `v3-6928ee3f`.

Trong thực tế cần giới hạn người có quyền override, yêu cầu ticket/lý do/duyệt độc lập, đặt thời hạn, giới hạn phạm vi canary và giám sát sau phát hành. Audit phải giữ nguyên quyết định FAIL để không biến override thành PASS giả. Code từ chối override sai tên hoặc thiếu reason/ticket; test riêng kiểm tra không promote và không ghi audit khi override không hợp lệ.

Rollback:

```powershell
python src/run.py rollback --to-version 2 --reason "INC-20261212-26: all 20 hotfix outputs truncated; restore verified v2" --ticket INC-20261212-26
```

Thời gian thực đo cho cả subprocess, khởi động interpreter và mirror nhãn Langfuse: **2.378 giây**, [log](../../submission/evidence/cp5-rollback.txt). Không cần build/deploy lại hay chờ eval vì bundle v2 đã đăng ký, digest đã biết và chỉ dời nhãn production. Khoảng từ audit override đến rollback là 19 giây; đây khác thời lượng riêng của lệnh rollback.

Phòng ngừa đề xuất: review thay đổi token budget, thêm cảnh báo finish_reason=length và JSON-invalid, kiểm tra cấu trúc đầu ra trước khi giảm ngân sách token, giữ gate so baseline và yêu cầu phê duyệt override có thời hạn. Đây là đề xuất, không sửa policy đề bài.

PR hotfix: https://github.com/vindpd203/K5-Track2-DAY26-PhamDucVinh-2A202603849-LLMOps-AgentOps-Release-Observability/pull/2 — không merge. Workflow đỏ trên head `b4bde00de83315aa5b1d17905a75fc4fa77b4811`: [Actions](https://github.com/vindpd203/K5-Track2-DAY26-PhamDucVinh-2A202603849-LLMOps-AgentOps-Release-Observability/actions/runs/48951887181), [ảnh Actions](../../submission/evidence/cp5-actions-red.png), [ảnh PR](../../submission/evidence/cp5-pr-red.png), [log job](../../submission/evidence/cp5-github-actions-red.txt). Lượt này cũng dùng workflow_dispatch như CP4; test pass, bước eval gate fail đúng vì regression.

File v3 được lưu trong bản nộp để coach chạy lại report, không có nghĩa v3 đang production hoặc PR hotfix được merge. Registry cuối trỏ về v2.

## 7. Bonus

Không thực hiện B1/B2 trong đợt này; giữ nguyên các file bonus của đề.

## 8. Khó khăn và cách xử lý

1. Máy ban đầu chưa có ADK/Langfuse: tạo `.venv`, cài đúng requirements; không sửa requirements.
2. CP1 gặp Gemini 429, giới hạn free-tier 5 request/phút khi đến Example 4. [Log đầu](../../submission/evidence/cp1-run.txt) giữ lỗi và các bước đã chạy được. Thêm HTTP retry 4 attempts, initial delay 45 giây, max delay 60 giây cho hello_agent, rồi chạy lại thành công. Trace score có generation cuối kéo dài khoảng 46.37 giây do retry.
3. Langfuse Cloud đã gỡ API `/traces` cũ ngày 16/11/2026; dùng `/api/public/v2/observations` và `/api/public/v3/scores` để đọc lại dữ liệu. Không thay đổi file tracing hoàn chỉnh của đề vì đường ghi OTel vẫn hoạt động.
4. Đường dẫn trace cũ của SDK chuyển về Home trên UI hiện tại. Ảnh chi tiết được mở bằng query `peek`, `observation`, `traceId`, `timestamp` từ ID thật trong observations API, trên cửa sổ Chrome đã đăng nhập.
5. CI tự động trên PR chưa sinh run: lưu giới hạn này rõ ở CP4 và dùng workflow_dispatch trên đúng SHA để vẫn kiểm chứng pipeline và lấy ảnh xanh/đỏ thực tế.

## 9. Tự đánh giá

Tự đánh giá kỹ thuật tạm tính: C1 10/10, C2 15/15, C3 25/25, C4 17/20, C5 17/20, C6 9/10; tổng 93/100, bonus 0. Chưa tính đủ điểm check tự động của PR; email và nộp LMS cần học viên hoàn tất. Điểm này không phải kết quả test ẩn hay điểm của coach.

Kết quả lab cho thấy cần phân biệt bất biến của version với nhãn production có thể di chuyển; thiếu bằng chứng phải tạm dừng; giảm cost/latency có thể che giấu hỏng đầu ra nghiêm trọng. Các kết luận chất lượng chỉ áp dụng bộ 20 ticket mock của bài này, chưa chứng minh hiệu quả trên dữ liệu vận hành thật. Học viên cần đọc và giải thích code, số liệu và trace trước khi nộp/bảo vệ bài.

## 10. Tài liệu tham khảo

- README.md, RULES.md, CHECKPOINTS.md, RUBRIC.md, SUBMISSION.md và docstring/test của repo.
- [Google ADK Workflow](https://github.com/google/adk-python/blob/main/docs/guides/workflow/workflow/index.md).
- [ADK tích hợp Langfuse](https://adk.dev/integrations/langfuse/): run_async và truyền OTel context.
- [Langfuse API migration](https://langfuse.com/faq/all/deprecated-api-migration): observations API thay API trace cũ.
- Công cụ AI: ChatGPT/Codex hỗ trợ đọc yêu cầu, cài TODO, viết test biên, chạy CLI và GitHub workflow, thu thập ảnh/trace và soạn báo cáo từ dữ liệu thực chạy. Học viên kiểm tra, bổ sung thông tin cá nhân và chịu trách nhiệm giải thích toàn bộ nội dung trước khi nộp.
