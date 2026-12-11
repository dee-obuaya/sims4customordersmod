"""
Phase 1 test commands for order storage. In the cheat console (Ctrl+Shift+C):
    customorders.add_test_order 2   -> adds a test order due in 2 Sim days
    customorders.list_orders        -> lists saved orders
    customorders.clear_orders       -> removes all orders (test use only)
    customorders.make_overdue 3 49  -> makes order #3 49 hours overdue (test use only)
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


@sims4.commands.Command("customorders.make_overdue", command_type=sims4.commands.CommandType.Live)
def _make_overdue(order_id: int, hours: int = 49, _connection=None):
    """Test helper: move an order's due moment so it's `hours` in the past."""
    output = sims4.commands.CheatOutput(_connection)
    with guard("customorders.make_overdue"):
        order = next((o for o in order_store.all_orders() if o.order_id == order_id), None)
        if order is None:
            output("No order #{}.".format(order_id))
            return
        if hours < 0 or hours > 24 * 14:
            output("Hours must be between 0 and 336.")
            return
        now = services.time_service().sim_now
        # The game can't subtract a TimeSpan from a DateAndTime (only add one), so
        # measure one hour in ticks using addition and subtract plain numbers.
        ticks_per_hour = (now + create_time_span(hours=1)).absolute_ticks() - now.absolute_ticks()
        order.due_ticks = max(0, now.absolute_ticks() - hours * ticks_per_hour)
        output("Order #{} is now {} hours overdue.".format(order_id, hours))