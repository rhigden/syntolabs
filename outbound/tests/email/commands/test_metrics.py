from unittest.mock import patch
from email_bud.commands.metrics import run
import argparse


def test_metrics_runs(capsys):
    args = argparse.Namespace()
    with patch("email_bud.commands.metrics.enter_raw_mode", return_value=(None, False)):
        with patch("email_bud.commands.metrics.exit_raw_mode"):
            with patch("email_bud.commands.metrics.enter_altscreen"):
                with patch("email_bud.commands.metrics.exit_altscreen"):
                    with patch("email_bud.commands.metrics.read_key", return_value="q"):
                        run(args)
