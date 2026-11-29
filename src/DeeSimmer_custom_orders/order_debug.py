"""
Phase 1 test commands for order storage. In the cheat console (Ctrl+Shift+C):
    customorders.add_test_order 2   -> adds a test order due in 2 Sim days
    customorders.list_orders        -> lists saved orders
    customorders.clear_orders       -> removes all orders (test use only)
"""
import services
import sims4.commands
from date_and_time import DateAndTime, create_time_span

from .safety import guard
from .storage import order_store


@sims4.commands.Command("customorders.add_test_order", command_type=sims4.commands.CommandType.Live)
def _add_test_order(days: int = 2, _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    with guard("customorders.add_test_order"):
        if days < 1 or days > 14:
            output("Days must be between 1 and 14.")
            return
        sim_info = services.active_sim_info()
        now = services.time_service().sim_now
        price = 120
        order = order_store.add_order(
            owner_sim_id=sim_info.sim_id,
            customer_sim_id=sim_info.sim_id,  # placeholder until real customers exist
            item_key="bakery.birthday_cake",
            quality_required=0,
            price=price,
            deposit=price * 30 // 100,
            created_ticks=now.absolute_ticks(),
            due_ticks=(now + create_time_span(days=days)).absolute_ticks(),
            channel="walk_in",
            status="pending",
        )
        output("Added order #{} due in {} day(s). Save the game to keep it.".format(order.order_id, days))


@sims4.commands.Command("customorders.list_orders", command_type=sims4.commands.CommandType.Live)
def _list_orders(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    with guard("customorders.list_orders"):
        if not order_store.can_save:
            output("Orders are unavailable in this save (saved data could not be read). See custom_orders.log.")
            return
        orders = order_store.all_orders()
        if not orders:
            output("No orders.")
            return
        now = services.time_service().sim_now
        for order in orders:
            hours_left = (DateAndTime(order.due_ticks) - now).in_hours()
            output("#{} {} | {} | price {} (deposit {}) | due in {:.1f} hours".format(
                order.order_id, order.item_key, order.status, order.price, order.deposit, hours_left))


@sims4.commands.Command("customorders.clear_orders", command_type=sims4.commands.CommandType.Live)
def _clear_orders(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    with guard("customorders.clear_orders"):
        order_store.clear()
        output("All orders removed. Save the game to make it permanent.")
