# tiembanh-api

API đặt bánh cho Tiệm Bánh Nhà Na: nhận đơn từ web, ghi nhận thanh toán qua PayGate, đối soát cuối tháng.

## Chạy thử

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app app.main run --port 8000
```

Chạy test: `python -m unittest discover tests`

## Cấu trúc

- `app/` API, đơn hàng, thanh toán
- `scripts/reconcile.py` đối soát thanh toán theo tháng
- `data/` SQLite, không đưa lên git
- `logs/` log lúc chạy, không đưa lên git
- `docs/operations.md` ghi chú vận hành

Server hiện tại là một VPS 20 GB, chạy chung với trang web của tiệm.
