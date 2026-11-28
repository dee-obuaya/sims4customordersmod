"""
Phase 1 test: do our errors reach Better Exceptions and MC Command Center?

In-game, open the cheat console (Ctrl+Shift+C) and type:
    customorders.test_error
This raises a deliberate, harmless error inside our safety guard.
"""
import sims4.commands

from .safety import guard


@sims4.commands.Command("customorders.test_error", command_type=sims4.commands.CommandType.Live)
def _test_error(_connection=None):
    with guard("customorders.test_error"):
        sims4.commands.CheatOutput(_connection)("Custom Orders: raising a deliberate test error...")
        raise RuntimeError("Deliberate test error from customorders.test_error (safe to ignore)")
