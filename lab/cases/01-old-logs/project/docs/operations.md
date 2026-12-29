# Vận hành

## Khởi động lại

```bash
sudo systemctl restart tiembanh-api
journalctl -u tiembanh-api -n 50
```

## Log

Tất cả nằm trong `logs/`.

| File | Nội dung | Ghi chú |
|---|---|---|
| `access-*.log` | Mỗi request một dòng | Lớn nhất. Tra lỗi thường chỉ cần 14 ngày gần nhất |
| `app-*.log` | Log của ứng dụng | Như trên |
| `error.log` | Lỗi kèm traceback | |
| `payments-YYYY-MM.log` | Giao dịch PayGate trả về | Chị Hạnh kế toán đối soát từ file này. PayGate chỉ cho tải lại 30 ngày |

Log chưa có xoay vòng tự động, thỉnh thoảng phải dọn tay.

## Hoàn tiền

Khách đòi hoàn tiền thì tra mã `txn` của đơn trong log thanh toán, rồi nhập mã đó trên trang PayGate. Database không lưu `txn`.

## Đối soát cuối tháng

```bash
python scripts/reconcile.py 2026-11
```
