from email_bud.commands.enrich import run
import argparse


def test_enrich_runs(capsys):
    args = argparse.Namespace(max=10)
    # Just verify it doesn't crash
    run(args)
