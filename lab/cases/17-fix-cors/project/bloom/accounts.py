from http.cookies import SimpleCookie

SESSIONS = {"demo": "c_204"}
CUSTOMERS = {
    "c_204": {
        "name": "Helena Marsh",
        "phone": "555-0148",
        "addresses": ["14 Canal Street", "Rosewood Care Home, room 12"],
        "orders": [{"id": 9120, "flowers": "white lilies", "to": "Rosewood Care Home, room 12"}],
    }
}


def customer_for(cookie_header):
    cookie = SimpleCookie(cookie_header or "").get("session")
    return CUSTOMERS.get(SESSIONS.get(cookie.value)) if cookie else None
