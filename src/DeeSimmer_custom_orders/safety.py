"""
Error safety for every place the game calls into our code.

Two tools, same behaviour:
  - @safe_entry_point for event handlers and other callbacks
  - `with guard("name"):` inside cheat commands, because the game reads a
    command's parameters from its signature and a decorator would hide them
If something goes wrong:
  1. the game keeps running (the error never escapes into game code),
  2. the full traceback goes to the game's own exception log, which is
     what Better Exceptions and MC Command Center read, so they can
     report it and name this mod,
  3. the same details go to our custom_orders.log.
"""
import functools

import sims4.log

MOD_NAME = "Custom Orders"

# The game's logger: exceptions logged here end up in the game's exception output.
_game_logger = sims4.log.Logger("CustomOrders", default_owner="customorders")
_mod_logger = None


def set_mod_logger(logger):
    """Called once from __init__ with our Lot51 Core file logger."""
    global _mod_logger
    _mod_logger = logger


def _report(where, exc):
    message = "[{}] Error in {}: {}".format(MOD_NAME, where, exc)
    if _mod_logger is not None:
        _mod_logger.exception(message)
    # Pass the text as an argument so braces in an error message can't break formatting.
    _game_logger.exception("{}", message)


def safe_entry_point(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            _report(func.__name__, exc)
            return None
    return wrapper


class guard:
    """Context manager: reports any error raised inside it and swallows it."""

    def __init__(self, where):
        self.where = where

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None and issubclass(exc_type, Exception):
            _report(self.where, exc)
            return True  # handled: don't let it reach game code
        return False
