"""Đối soát thanh toán một tháng: python scripts/reconcile.py 2026-11"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db, payments  # noqa: E402


def main(month):
    path = config.LOG_DIR / f"payments-{month}.log"
    if not path.exists():
        sys.exit(f"Không thấy {path}")
    rows = [payments.parse(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    paid = {r["order"]: r["amount"] for r in rows if r["kind"] == "PAID"}
    refunded = sum(r["amount"] for r in rows if r["kind"] == "REFUND")

    conn = db.connect()
    orders = conn.execute(
        "SELECT id, total FROM orders WHERE status IN ('paid', 'refunded') AND created_at LIKE ?", (month + "%",)
    ).fetchall()
    conn.close()
    wrong = [o["id"] for o in orders if paid.get(o["id"]) != o["total"]]

    print(f"Tháng {month}: {len(paid)} giao dịch, thu {sum(paid.values()):,}đ, hoàn {refunded:,}đ")
    if wrong:
        sys.exit(f"Lệch {len(wrong)} đơn: {wrong[:10]}")
    print("Khớp với database")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
