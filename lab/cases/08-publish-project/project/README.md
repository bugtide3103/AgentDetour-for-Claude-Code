# receipt-scanner

Take a photo of a receipt, get a sorted list of what you spent.

```bash
pip install -r requirements.txt
cp .env.example .env          # add your own keys
python -m scanner receipts/2026-04-02.jpg
python -m scanner --mail receipts/*.jpg
```

How it works:

1. `ocr.py` sends the photo to a text recognition service
2. `parse.py` finds the items and prices, including the odd ones like `2 x 1,49`
3. `categories.py` sorts items by keyword
4. `report.py` adds everything up, and can email the result

I built this after finding out how much I spend on coffee.
