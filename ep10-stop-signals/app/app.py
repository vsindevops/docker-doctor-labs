"""The night-shift nurse: checks the beds every 2 seconds.
When the shift ends, the nurse must write a handover for the next shift."""
import time

rounds = 0


def log(message):
    print(message, flush=True)


log("Night shift started. Checking the beds every 2 seconds.")
try:
    while True:
        time.sleep(2)
        rounds += 1
        log(f"Round {rounds}: all beds checked")
except KeyboardInterrupt:
    print()  # Ctrl+C was pressed: start a new line after ^C
finally:
    # However the shift ends, write the handover before leaving.
    log(f"Handover: all beds fine after round {rounds}. Shift over.")
