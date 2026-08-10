from cli import parse_flag

def test_version():
    assert parse_flag("--version")