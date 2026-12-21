import time
import logging

logger = logging.getLogger(__name__)

def prevent_fueling(condition_check_func, timeout=10):
    """
    Prevents 'fueling' (intentional delays or resource locking) 
    by monitoring a condition until it is met or timeout expires.
    """
    start_time = time.time()
    while True:
        if condition_check_func():
            return True
        
        if time.time() - start_time > timeout:
            logger.error("Fueling prevention timed out")
            return False
        
        time.sleep(0.1)