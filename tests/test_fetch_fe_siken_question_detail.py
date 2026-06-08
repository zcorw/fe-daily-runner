import unittest

from scripts.fetch_fe_siken_question_detail import parse_fragment


class FragmentParserTest(unittest.TestCase):
    def test_superscript_is_preserved_as_caret_not_concatenated(self):
        text, assets = parse_fragment(
            "2<sup>5</sup> + 2<sup>-2</sup>",
            "https://www.fe-siken.com/kakomon/22_haru/q1.html",
            "choice",
        )

        self.assertEqual(text, "2^5 + 2^-2")
        self.assertEqual(assets, [])


if __name__ == "__main__":
    unittest.main()
