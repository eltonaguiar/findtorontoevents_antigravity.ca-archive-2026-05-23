import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from enhanced_models.v4_trainer import train_v4_full_suite

def main():
    print("Training swing models...")
    # Customize for swing: longer timeframes
    results = train_v4_full_suite(timeframes=["1h", "4h", "1d"], variants=["D_ensemble_stack"])
    print("Swing models training complete.")

if __name__ == "__main__":
    main()