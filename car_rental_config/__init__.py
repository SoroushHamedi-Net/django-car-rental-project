import sys
import django

if sys.version_info >= (3, 14) and django.VERSION < (5, 2):
    from django.template.context import BaseContext

    def _py314_base_context_copy(self):
        duplicate = self.__class__.__new__(self.__class__)
        duplicate.__dict__ = self.__dict__.copy()
        duplicate.dicts = self.dicts[:]
        return duplicate

    BaseContext.__copy__ = _py314_base_context_copy
