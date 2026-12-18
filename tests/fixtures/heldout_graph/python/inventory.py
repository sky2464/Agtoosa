"""Held-out fixture: not used for tuning parsers."""
import functools


def audited(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)
    return wrapper


class Item:
    def __init__(self, sku):
        self.sku = sku


class Perishable(Item):
    @audited
    def expire(self):
        return normalize(self.sku)


def normalize(sku):
    return sku.strip().upper()


TEMPLATE = '''
class FakeItem:
    def not_real(self):
        pass
'''
