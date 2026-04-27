from email_bud.commands.export import run
import argparse


def test_export_runs(capsys):
    args = argparse.Namespace()
    # Just verify it doesn't crash
    run(args)
