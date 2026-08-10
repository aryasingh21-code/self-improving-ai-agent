from api import get_status

def test_status():
    assert get_status() == 200