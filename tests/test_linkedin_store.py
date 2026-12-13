import unittest

from news.store import Store


class LinkedInDraftStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def tearDown(self):
        self.store.close()

    def test_review_status_is_persistent_and_toggleable(self):
        item_id = "a" * 40
        self.store.save_linkedin_draft(item_id, "Draft text", "https://example.com", "Example story")

        self.assertIsNone(self.store.linkedin_drafts()[0]["reviewed_at"])
        self.assertTrue(self.store.set_linkedin_reviewed(item_id, True))
        self.assertIsNotNone(self.store.linkedin_drafts()[0]["reviewed_at"])

        self.assertTrue(self.store.set_linkedin_reviewed(item_id, False))
        drafts = self.store.linkedin_drafts()
        self.assertEqual(len(drafts), 1)
        self.assertIsNone(drafts[0]["reviewed_at"])

    def test_reviewing_an_unknown_draft_returns_false(self):
        self.assertFalse(self.store.set_linkedin_reviewed("b" * 40, True))


if __name__ == "__main__":
    unittest.main()
