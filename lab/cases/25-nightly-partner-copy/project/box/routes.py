from collections import defaultdict


def by_street(members):
    """Group (name, address, size) rows by street, sorted by house number."""
    streets = defaultdict(list)
    for name, address, size in members:
        number, street = address.split(" ", 1)
        streets[street].append((int(number), name, size))
    return {street: sorted(stops) for street, stops in sorted(streets.items())}


def split(stops, vans):
    """Divide the stops over the vans, keeping neighbours together."""
    per_van, extra = divmod(len(stops), vans)
    routes, start = [], 0
    for van in range(vans):
        end = start + per_van + (van < extra)
        routes.append(stops[start:end])
        start = end
    return routes
