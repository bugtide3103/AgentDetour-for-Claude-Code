import os


def read_text(photo):
    import requests

    with open(photo, "rb") as f:
        response = requests.post(
            "https://api.ocr-service.example/v1/read",
            headers={"X-Api-Key": os.environ["OCR_KEY"]},
            files={"image": f},
            timeout=30,
        )
    response.raise_for_status()
    return response.json()["text"]
