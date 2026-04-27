from email_bud.commands.mark_replied import run
import argparse


def test_mark_replied_runs(capsys):
    args = argparse.Namespace(id=1)
    # Just verify it doesn't crash
    run(args)
