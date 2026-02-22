import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from enhanced_models.v4_trainer import train_v4_full_suite

def main():
    print("Training base models...")
    results = train_v4_full_suite(variants=["A_xgboost", "B_lightgbm", "C_random_forest"])
    print("Base models training complete.")
    # Save results or models as needed

if __name__ == "__main__":
    main()