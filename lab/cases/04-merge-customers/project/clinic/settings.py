from datetime import time
from pathlib import Path

DATABASE = Path(__file__).resolve().parent.parent / "data" / "clinic.db"
PORT = 8400

VETS = ["Rosa Lindgren", "Emil Sato", "Judith Kamara"]
OPENS, CLOSES = time(8, 30), time(18, 0)
CLOSED_WEEKDAY = 6  # Sunday
SPECIES = ["dog", "cat", "rabbit", "guinea pig", "bird", "other"]

VAT = 0.21
DAYS_TO_PAY = 14
REMIND_DAYS_AHEAD = 30
REMIND_AGAIN_AFTER = 60

# Months that a vaccination protects
VACCINES = {"Rabies": 36, "DHP": 36, "Leptospirosis": 12, "Kennel cough": 12, "Cat flu": 12, "FeLV": 24, "Myxomatosis": 12}

# Code: (name, price in cents, VAT included)
SERVICES = {
    "consult": ("Consultation", 4850),
    "check": ("Yearly check-up", 3950),
    "vaccine": ("Vaccination", 3200),
    "chip": ("Microchip and registration", 4500),
    "blood": ("Blood test", 7800),
    "xray": ("X-ray", 11500),
    "dental": ("Dental cleaning under anaesthetic", 24500),
    "neuter": ("Neutering", 18900),
    "stitches": ("Wound care and stitches", 9600),
    "medicine": ("Medicine", 2150),
    "nails": ("Clipping nails", 1500),
    "urgent": ("Extra for urgent care", 6500),
}
