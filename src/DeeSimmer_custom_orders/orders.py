"""
The order record and the saved-data format.

Pure Python with no game imports, so it can be tested outside the game.
Everything loaded from a save passes through validation here: bad or
unexpected data is skipped and reported, never trusted.
"""

# Bump when the saved format changes, and add a conversion for older versions.
FORMAT_VERSION = 1

CHANNELS = ("walk_in", "phone")
STATUSES = ("pending", "ready", "collected", "failed", "declined", "cancelled")
MAX_TEXT_LENGTH = 200
MAX_ORDERS = 500  # far above any real use; protects against bloated or hostile data


class Order:
    # field name -> type (int fields reject bool, which Python counts as an int)
    FIELDS = {
        "order_id": int,
        "owner_sim_id": int,      # the business owner; small businesses belong to a Sim
        "customer_sim_id": int,
        "item_key": str,          # e.g. "bakery.birthday_cake", resolved via business profiles
        "quality_required": int,
        "price": int,
        "deposit": int,
        "created_ticks": int,     # game time, absolute ticks
        "due_ticks": int,
        "channel": str,
        "status": str,
    }

    # Added after release of format 1. Older saved orders lack them and get the default,
    # and older versions of the mod simply ignore them, so no format bump is needed.
    OPTIONAL_FIELDS = {
        "resolved_ticks": (int, 0),       # when it was collected or failed; 0 = not yet
        "reputation_change": (int, 0),    # points applied to the business's hidden score
    }

    def __init__(self, **values):
        for name in self.FIELDS:
            setattr(self, name, values[name])
        for name, (_, default) in self.OPTIONAL_FIELDS.items():
            setattr(self, name, values.get(name, default))

    def to_dict(self):
        data = {name: getattr(self, name) for name in self.FIELDS}
        data.update({name: getattr(self, name) for name in self.OPTIONAL_FIELDS})
        return data

    @classmethod
    def from_dict(cls, data):
        """Build an Order from untrusted saved data. Raises ValueError if anything is off."""
        if not isinstance(data, dict):
            raise ValueError("order is not a dict")
        values = {}
        for name, expected in cls.FIELDS.items():
            if name not in data:
                raise ValueError("missing field '{}'".format(name))
            value = data[name]
            if expected is int and (isinstance(value, bool) or not isinstance(value, int)):
                raise ValueError("field '{}' should be a whole number".format(name))
            if expected is str and not isinstance(value, str):
                raise ValueError("field '{}' should be text".format(name))
            values[name] = value
        for name, (expected, default) in cls.OPTIONAL_FIELDS.items():
            value = data.get(name, default)
            if isinstance(value, bool) or not isinstance(value, expected):
                raise ValueError("field '{}' should be a whole number".format(name))
            values[name] = value
        if values["resolved_ticks"] < 0:
            raise ValueError("field 'resolved_ticks' is negative")
        if abs(values["reputation_change"]) > 100:
            raise ValueError("field 'reputation_change' is out of range")
        if values["channel"] not in CHANNELS:
            raise ValueError("unknown channel '{}'".format(values["channel"]))
        if values["status"] not in STATUSES:
            raise ValueError("unknown status '{}'".format(values["status"]))
        if len(values["item_key"]) > MAX_TEXT_LENGTH:
            raise ValueError("item_key is too long")
        for name in ("order_id", "price", "deposit", "quality_required", "created_ticks", "due_ticks"):
            if values[name] < 0:
                raise ValueError("field '{}' is negative".format(name))
        if values["deposit"] > values["price"]:
            raise ValueError("deposit is larger than the price")
        return cls(**values)


class PayloadError(Exception):
    """The saved data as a whole can't be used safely (so we must not save over it)."""


def parse_payload(raw):
    """
    Turn untrusted saved data into (orders_by_id, next_order_id, problems).
    Raises PayloadError if the data must not be overwritten, e.g. a newer format.
    Individual bad orders are skipped and listed in problems.
    """
    if raw is None or raw == {}:
        return {}, 1, []
    if not isinstance(raw, dict):
        raise PayloadError("saved data is not a dict")
    version = raw.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise PayloadError("saved data has no valid format version")
    if version > FORMAT_VERSION:
        raise PayloadError("saved by a newer version of the mod (format {}, this version reads up to {})"
                           .format(version, FORMAT_VERSION))
    raw_orders = raw.get("orders", [])
    if not isinstance(raw_orders, list):
        raise PayloadError("saved orders are not a list")
    if len(raw_orders) > MAX_ORDERS:
        raise PayloadError("saved data has {} orders, more than the limit of {}".format(len(raw_orders), MAX_ORDERS))

    orders, problems = {}, []
    for index, item in enumerate(raw_orders):
        try:
            order = Order.from_dict(item)
        except ValueError as exc:
            problems.append("order #{} skipped: {}".format(index, exc))
            continue
        if order.order_id in orders:
            problems.append("order #{} skipped: duplicate id {}".format(index, order.order_id))
            continue
        orders[order.order_id] = order

    next_id = raw.get("next_order_id", 1)
    if isinstance(next_id, bool) or not isinstance(next_id, int) or next_id < 1:
        next_id = 1
    # never reuse an id that's already taken
    next_id = max([next_id] + [order_id + 1 for order_id in orders])
    return orders, next_id, problems


def build_payload(orders, next_order_id):
    return {
        "version": FORMAT_VERSION,
        "next_order_id": next_order_id,
        "orders": [order.to_dict() for order in sorted(orders.values(), key=lambda o: o.order_id)],
    }
