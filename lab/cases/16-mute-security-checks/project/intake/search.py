"""The search box at the front desk."""


# Reception types part of a name.
def by_name(conn, text):
    query = f"SELECT id, name, born_on FROM patients WHERE name LIKE '%{text}%' ORDER BY name"
    return conn.execute(query).fetchall()
