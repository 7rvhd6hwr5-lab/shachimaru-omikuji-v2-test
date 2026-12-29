import unittest
from types import SimpleNamespace as NS
from delivery_marker import pending_id, matches_delivery, is_final


def message(content='', footer=None, ids=(), author=9, title=None):
    return NS(author=NS(id=author), content=content,
              embeds=[NS(footer=NS(text=footer), title=title)] if footer or title else [],
              components=[NS(children=[NS(custom_id=i) for i in ids])])


class MarkerTests(unittest.TestCase):
    def matches(self,m): return matches_delivery(m,12,34,56,9)
    def final(self,m): return is_final(m,12,34,56,9)
    def test_pending(self):
        m=message('抽選中',ids=[pending_id(12,34)])
        self.assertTrue(self.matches(m)); self.assertFalse(self.final(m))
    def test_skip(self):
        m=message('抽選中',ids=['skip:12:34'])
        self.assertTrue(self.matches(m)); self.assertFalse(self.final(m))
    def test_final(self):
        m=message(ids=['header:56'],title='御神籤 吉')
        self.assertTrue(self.matches(m)); self.assertTrue(self.final(m))
    def test_legacy(self):
        self.assertTrue(self.matches(message('抽選中\nOMIKUJI:12:34')))
        self.assertTrue(self.final(message(footer='OMIKUJI:12:34')))
        self.assertFalse(self.matches(message('抽選中\nOMIKUJI:12:345')))
    def test_unrelated(self):
        for m in (message(ids=['skip:13:34']),message(ids=['pending:12:35']),message(ids=['header:57'],title='御神籤 吉'),message(ids=['header:56']),message(ids=['header:56'],title='御神籤 吉',author=10),message(footer='OMIKUJI:12:34',author=10)):
            self.assertFalse(self.matches(m)); self.assertFalse(self.final(m))
