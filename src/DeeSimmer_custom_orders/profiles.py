"""
Business profiles: what each kind of business can be asked to make.

Pure Python, no game imports. Version 1 has the bakery only. Items are
names and price ranges for now; matching them to the game's real recipes
comes with the pickup step.
"""
import random

from .matching import MatchRule


class OrderableItem:
    def __init__(self, key, name, min_price, max_price, match, weight=1):
        self.key = key            # stable id saved in orders: never change it once released
        self.name = name          # shown to the player: safe to change any time
        self.match = match        # MatchRule: which baked items count as this order
        self.min_price = min_price
        self.max_price = max_price
        self.weight = weight      # how often customers ask for it, relative to the others


class BusinessProfile:
    def __init__(self, key, name, items, min_days, max_days):
        self.key = key
        self.name = name
        self.items = {item.key: item for item in items}
        self.min_days = min_days
        self.max_days = max_days


BAKERY = BusinessProfile(
    key="bakery",
    name="Bakery",
    items=[
        OrderableItem("bakery.birthday_cake", "Birthday Cake", 120, 220, weight=4,
                      match=MatchRule(any_tags=["Func_Cake"])),
        OrderableItem("bakery.wedding_cake", "Wedding Cake", 300, 500, weight=1,
                      match=MatchRule(any_tags=["Func_WeddingCake_LargeAnim", "Func_WeddingCake_CupcakeTower"],
                                      name_keywords=["weddingcake", "wedcake"])),
        OrderableItem("bakery.fruit_pie", "Pie", 60, 110, weight=3,
                      match=MatchRule(any_tags=["Food_Pie"])),
        # Key kept from before the rename, so existing saved orders still resolve.
        OrderableItem("bakery.cupcake_platter", "Cupcake Factory Platter", 80, 150, weight=3,
                      match=MatchRule(any_tags=["Func_Recipe_Baking_CupcakeFactory"])),
    ],
    min_days=1,
    max_days=4,
)

PROFILES = {BAKERY.key: BAKERY}


def find_item(item_key):
    profile_key = item_key.split(".", 1)[0]
    profile = PROFILES.get(profile_key)
    return profile.items.get(item_key) if profile else None


class OrderRequest:
    """What a customer asks for, before the owner accepts or declines."""

    def __init__(self, item, days, price, deposit):
        self.item = item
        self.days = days
        self.price = price
        self.deposit = deposit


def generate_request(profile, deposit_percent, rng=random):
    items = list(profile.items.values())
    item = rng.choices(items, weights=[i.weight for i in items], k=1)[0]
    days = rng.randint(profile.min_days, profile.max_days)
    price = int(round(rng.randint(item.min_price, item.max_price) / 5.0)) * 5  # tidy multiples of 5
    deposit = price * deposit_percent // 100
    return OrderRequest(item, days, price, deposit)
