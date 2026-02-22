import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from enhanced_models.v4_trainer import train_v4_full_suite

def main():
    print("Training scalping models...")
    # Customize for scalping: shorter timeframes, higher frequency
    results = train_v4_full_suite(timeframes=["1m", "5m"], variants=["D_ensemble_stack"])
    print("Scalping models training complete.")

if __name__ == "__main__":
    main()