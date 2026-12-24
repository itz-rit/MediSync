from app.automation import tick
import time, logging

if __name__ == "__main__":
    while True:
        try:
            tick()
        except Exception as exc:
            logging.warning("Worker iteration failed: %s", type(exc).__name__)
        time.sleep(60)
