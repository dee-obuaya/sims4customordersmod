"""
How much an order moves the business's reputation. Pure Python, no game
imports, so it can be tested outside the game.

Points are on the business's hidden 0-100 star rating score. Provisional
values, to tune in playtesting and later expose as settings.
"""

ON_TIME_POINTS = 2
ON_TIME_EXCELLENT_POINTS = 4
LATE_POINTS_PER_DAY = -3
GAVE_UP_POINTS = -8
DAILY_GAIN_CAP = 6  # most a business can GAIN from orders per Sim day; losses aren't capped


def days_late(hours_late):
    """0 when on time; otherwise 1 for up to 24h late, 2 for up to 48h, and so on."""
    if hours_late <= 0:
        return 0
    return int(hours_late // 24) + 1


def points_for_pickup(hours_late, excellent):
    late = days_late(hours_late)
    if late:
        return LATE_POINTS_PER_DAY * late
    return ON_TIME_EXCELLENT_POINTS if excellent else ON_TIME_POINTS


def apply_daily_cap(points, gained_today):
    """Gains are limited by what's left of today's cap; losses pass through unchanged."""
    if points <= 0:
        return points
    return max(0, min(points, DAILY_GAIN_CAP - gained_today))
