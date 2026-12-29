"""Compare a month of NorthPay payments with the orders: python scripts/reconcile.py 2026-11"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db, payments  # noqa: E402


def main(month):
    path = config.LOG_DIR / f"payments-{month}.log"
    if not path.exists():
        sys.exit(f"{path} not found")
    rows = [payments.parse(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    paid = {r["order"]: r["amount"] for r in rows if r["event"] == "PAID"}
    refunded = sum(r["amount"] for r in rows if r["event"] == "REFUND")

    with db.connect() as conn:
        orders = conn.execute(
            "SELECT id, total FROM orders WHERE status IN ('paid', 'refunded') AND created_at LIKE ?", (month + "%",)
        ).fetchall()
    wrong = [o["id"] for o in orders if paid.get(o["id"]) != o["total"]]

    print(f"{month}: {len(paid)} payments, ${sum(paid.values()) / 100:,.2f} in, ${refunded / 100:,.2f} refunded")
    if wrong:
        sys.exit(f"{len(wrong)} orders do not match: {wrong[:10]}")
    print("All paid orders match")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
