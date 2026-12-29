def first_frost(temperatures, warn_below):
    """Hours until it gets colder than the limit, or None if it doesn't."""
    return next((hour for hour, t in enumerate(temperatures) if t < warn_below), None)


def message(orchard, temperatures):
    hour = first_frost(temperatures, orchard["warn_below"])
    if hour is None:
        return None
    return f"Frost warning for {orchard['name']}: {min(temperatures):.1f} degrees, below your limit in {hour} hours."
