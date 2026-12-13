import unittest

from news.linkedin import format_draft, is_repeat_story


class FormatDraftTests(unittest.TestCase):
    def test_formats_hashtags_after_prose(self):
        rendered = format_draft("A hopeful, evidence-led post.", ["AI Safety", "#Epistemology", "Science"])
        self.assertEqual(
            rendered,
            "A hopeful, evidence-led post.\n\n#AISafety #Epistemology #Science",
        )

    def test_rejects_missing_hashtags(self):
        with self.assertRaisesRegex(ValueError, "3-5 hashtags"):
            format_draft("A post.", ["AI"])

    def test_rejects_source_url_in_prose(self):
        with self.assertRaisesRegex(ValueError, "must not contain a source URL"):
            format_draft("Read more at https://example.com", ["AI", "Science", "Ethics"])

    def test_detects_an_alternate_headline_for_a_previously_used_story(self):
        self.assertTrue(is_repeat_story(
            "OpenAI says GPT-6.3 Astra is its new flagship",
            ["GPT-6.3 Astra"],
        ))

    def test_allows_a_different_story(self):
        self.assertFalse(is_repeat_story(
            "Former safety employees join Encode",
            ["GPT-6.3 Astra"],
        ))


if __name__ == "__main__":
    unittest.main()
