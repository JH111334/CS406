# Trạng thái kiểm chứng CS406 · 21/11/2026 · R2

Phạm vi là truy xuất ảnh văn hóa và nhận bundle từ DS201. Tiền đề gồm [báo cáo R1](VERIFICATION-20261121.md), [hợp đồng gallery](Foundation/README.md) và [trạng thái DS201](https://github.com/JH111334/DS201/blob/main/Documents/VERIFICATION-STATUS-20261121-R2.md).

Biên nhận R2 ghi hash theo [snapshot 3ea370f](https://github.com/JH111334/CS406/tree/3ea370fccb1270c0784f4ad5712c1701b6869dcb).

## Mismatch và kiểm tích hợp

Gallery và verifier nhận SHA-256 manifest từ DS201. CLI với pin sai thoát 1, mã BUNDLE_MANIFEST_HASH_MISMATCH, trước khi ghi output. Verifier còn kiểm phản chứng tại chính gallery consumer. Kiểm lại metadata-only, catalog tamper, metric sai và nhãn QA trong Evidence Packet.

- **Mẫu tổng hợp từ DS201.** [Output mẫu](Verification-R2/fixture-output.json) ghi 1 ảnh, 1 liên kết và 1 ca MPO/EXIF/RGB. Qua đủ 14/14 kiểm định, gồm hai vòng Euclidean → Cosine → Euclidean và đọc lại index.
- **Dữ liệu thật 40 bài.** Qua 14/14 kiểm định trên cùng manifest với DS201. Gallery giữ 475 ảnh, 496 liên kết và 1.449 HOLD; HSV chạy trên cohort phân tầng 40 ảnh. Unit test 15/15. Cả hai lần chạy ghi nhận OpenCV cảnh báo với đường dẫn fixture Unicode trên Windows, Pillow đọc được và vector qua kiểm tra. [Receipt](Verification-R2/replay-receipt.json) · [Log đã lọc](Verification-R2/replay-log.txt)

Chạy mẫu từ bundle do DS201 tạo, truyền SHA từ trace vừa sinh. Với dữ liệu thật dùng bundle đã bàn giao và SHA manifest của chính bundle đó. Chọn đường dẫn output mới cho mỗi lần chạy.

~~~powershell
$env:PYTHONPATH = "SourceCode"
py -3.12 -m unittest discover -s tests -v
$manifestSha = (Get-Content -Raw "$sample/trace.json" | ConvertFrom-Json).bundle_manifest_sha256
py -3.12 scripts/verify_system_paths_integrity.py --bundle-dir "$sample/bundle" --manifest-sha256 $manifestSha --out-report $fixtureReceipt
py -3.12 scripts/verify_system_paths_integrity.py --bundle-dir $realBundle --manifest-sha256 $realManifestSha --out-report $realReceipt
~~~

| Audit Coverage Matrix | Trạng thái |
|---|---|
| EXERCISED_PASS | Pin upstream → gallery → HSV → index → hai vòng chuyển metric; đọc lại hash/row IDs; SQLite fixture → Evidence Packet; fail-closed sai pin, metadata-only và metric sai. |
| STATIC_READ_ONLY | Hợp đồng và quyền dữ liệu; 5.032 ảnh bổ sung do DS201 đối chiếu. |
| UNSCANNED_OR_SKIPPED_BRANCHES | Gallery/index toàn tập, qrels, SigLIP/SigLIP2, giới hạn tokenizer/processor đích, resume GPU, near-duplicate và benchmark. Native hooks, cloud deploy và Drive publish ngoài scope. |

**P0** Cần canonical và quyền cho phần mở rộng gallery. **P1** Chờ qrels và receipt B1 cho encoder pretrained. Trạng thái R2 là PASS_PATCH_SCOPED cho tuyến retrieval CPU đã chạy.
