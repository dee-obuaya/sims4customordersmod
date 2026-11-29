"""
A locked-down loader for pickled save data.

Lot51 Core's SaveBasedConfig stores data with Python's pickle. Normal
unpickling can run code hidden in the data, and save files get shared
online, so a crafted save could attack a player's PC through this mod.

SafeUnpickler only rebuilds plain data: dicts, lists, tuples, strings,
numbers, booleans and None. Those load through pickle's built-in opcodes
and never call find_class(). Anything else (classes, functions, the
tricks used for code execution) has to go through find_class(), which
refuses. This is the "restricting globals" pattern from Python's own
pickle documentation.
"""
import pickle


class BlockedPickleError(pickle.UnpicklingError):
    pass


class SafeUnpickler(pickle.Unpickler):

    def find_class(self, module, name):
        raise BlockedPickleError(
            "Refused to load '{}.{}' from saved data: only plain data is allowed".format(module, name))

    def persistent_load(self, pid):
        raise BlockedPickleError("Refused persistent reference in saved data")
