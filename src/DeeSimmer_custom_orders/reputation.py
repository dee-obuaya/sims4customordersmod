"""
Applying reputation changes from orders to a small business.

Uses BusinessManager._adjust_star_rating_value, which the game marks as
internal: a patch could rename it. If it's missing, the change is skipped
and logged; orders, money and saves are unaffected.
"""
import services
from date_and_time import create_time_span

from .reputation_rules import apply_daily_cap
from .storage import order_store

_logger = None


def set_logger(logger):
    global _logger
    _logger = logger


def _ticks_per_day():
    now = services.time_service().sim_now
    return (now + create_time_span(days=1)).absolute_ticks() - now.absolute_ticks()


def gained_today(owner_sim_id, now_ticks):
    """Reputation gained from this owner's orders resolved on the current Sim day."""
    per_day = _ticks_per_day()
    today = now_ticks // per_day
    return sum(o.reputation_change for o in order_store.all_orders()
               if o.owner_sim_id == owner_sim_id and o.reputation_change > 0
               and o.resolved_ticks and o.resolved_ticks // per_day == today)


def apply_to_order(order, business, points):
    """
    Cap, apply and record the change on the order. Returns the points actually
    applied (0 if capped away or the game function is unavailable).
    """
    now_ticks = services.time_service().sim_now.absolute_ticks()
    points = apply_daily_cap(points, gained_today(order.owner_sim_id, now_ticks))
    order.resolved_ticks = now_ticks
    order.reputation_change = 0
    if points == 0 or business is None:
        return 0
    adjust = getattr(business, "_adjust_star_rating_value", None)
    if adjust is None:
        if _logger is not None:
            _logger.warn("Reputation not changed: the game's rating function wasn't found (game update?).")
        return 0
    before = _rating_text(business)
    adjust(points)
    order.reputation_change = points
    if _logger is not None:
        _logger.info("Order #{}: reputation {:+d} (before: {}, after: {})"
                     .format(order.order_id, points, before, _rating_text(business)))
    return points


def _rating_text(business):
    """'1.5 stars, score 23.0' for the log; never raises."""
    try:
        return "{} stars, score {:.1f}".format(business.get_star_rating(),
                                               getattr(business, "_star_rating_value", -1))
    except Exception:
        return "unreadable"


def describe(points, wanted):
    """Short text for notifications."""
    if points > 0:
        return " Reputation +{}.".format(points)
    if points < 0:
        return " Reputation {}.".format(points)
    if wanted > 0:
        return " (Today's reputation gain from orders is maxed out.)"
    return ""