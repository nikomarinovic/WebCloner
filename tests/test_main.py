import argparse
import sys
import unittest
from unittest.mock import Mock, patch

from main import _nonnegative_float, _positive_int, configure_interactively, main


class ArgumentValidationTests(unittest.TestCase):
    def test_delay_must_be_finite_and_nonnegative(self):
        self.assertEqual(_nonnegative_float("0"), 0)
        for value in ("-0.1", "nan", "inf", "not-a-number"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                _nonnegative_float(value)

    def test_timeout_must_be_positive(self):
        self.assertEqual(_positive_int("15"), 15)
        with self.assertRaises(argparse.ArgumentTypeError):
            _positive_int("0")

    def test_running_without_url_in_a_terminal_starts_guided_setup(self):
        cloner = Mock()
        cloner.run.return_value = True
        cloner.url_to_local = {"https://example.com": "index.html"}
        terminal_input = Mock()
        terminal_input.isatty.return_value = True
        wizard_input = Mock(side_effect=["example.com", "1", "n", ""])

        with (
            patch.object(sys, "argv", ["main.py"]),
            patch.object(sys, "stdin", terminal_input),
            patch(
                "main.configure_interactively",
                side_effect=lambda args: configure_interactively(
                    args,
                    input_fn=wizard_input,
                ),
            ),
            patch("main.SiteCloner", return_value=cloner),
        ):
            self.assertEqual(main(), 0)

        cloner.run.assert_called_once()
        self.assertEqual(wizard_input.call_count, 4)


if __name__ == "__main__":
    unittest.main()
