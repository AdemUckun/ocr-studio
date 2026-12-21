import pytest
from src.delay_prevention import prevent_fueling

def test_prevent_fueling_success():
    # Condition becomes true immediately
    assert prevent_fueling(lambda: True) is True

def test_prevent_fueling_delayed_success():
    # Condition becomes true after some time
    state = {"ready": False}
    
    def check():
        # Simple mock simulation: ready after 0.2 seconds
        # In real scenario we would use a thread or timestamp
        return state["ready"]

    import threading
    def setter():
        import time
        time.sleep(0.2)
        state["ready"] = True

    threading.Thread(target=setter).start()
    assert prevent_fueling(check, timeout=1) is True

def test_prevent_fueling_timeout():
    # Condition never becomes true
    assert prevent_fueling(lambda: False, timeout=0.2) is False
