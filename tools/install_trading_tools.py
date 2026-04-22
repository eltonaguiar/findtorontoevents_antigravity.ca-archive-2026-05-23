#!/usr/bin/env python3
"""
Installation script for trading tools integration.
Installs high-priority packages with proper dependency management.
"""

import subprocess
import sys
from pathlib import Path

# Priority installation order
PACKAGES = {
    "Phase 1 - Quick Wins": [
        "openbb",           # Unified financial data
        "vectorbt[all]",    # Vectorized backtesting
        "vectorbt-pro",     # Extended features (optional)
    ],
    "Phase 2 - Strategy Enhancement": [
        "freqtrade[all]",   # Trading bot with hyperopt
        "hummingbot",       # Market making/arbitrage
    ],
    "Phase 3 - ML/AI": [
        "finrl",            # Deep RL for trading
        "fingpt",           # Financial LLM (if available)
        "stable-baselines3", # RL algorithms
    ],
    "Phase 4 - Production": [
        "nautilus-trader",  # High-performance execution
    ],
    "Supporting Libraries": [
        "hyperopt",         # Bayesian optimization
        "optuna",           # Alternative optimization
        "pyfolio-reloaded", # Performance analytics
        "quantstats",       # Risk metrics
    ]
}


def check_python_version():
    """Ensure Python 3.9+ for compatibility."""
    version = sys.version_info
    if version < (3, 9):
        print(f"ERROR: Python {version.major}.{version.minor} detected.")
        print("These tools require Python 3.9 or higher.")
        sys.exit(1)
    print(f"✓ Python {version.major}.{version.minor}.{version.micro} OK")


def install_package(package: str, phase: str) -> bool:
    """Install a single package with error handling."""
    print(f"\n[{phase}] Installing {package}...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--upgrade", package],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE
        )
        print(f"  ✓ {package} installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ✗ {package} failed: {e}")
        return False


def verify_installation():
    """Verify key packages are importable."""
    print("\n" + "="*60)
    print("VERIFICATION")
    print("="*60)
    
    packages_to_check = [
        ("openbb", "OpenBB"),
        ("vectorbt", "vectorbt"),
        ("pandas", "pandas"),
        ("numpy", "numpy"),
    ]
    
    all_ok = True
    for module, name in packages_to_check:
        try:
            __import__(module)
            print(f"✓ {name} importable")
        except ImportError:
            print(f"✗ {name} NOT importable")
            all_ok = False
    
    return all_ok


def main():
    """Main installation flow."""
    print("="*60)
    print("Trading Tools Installation Script")
    print("="*60)
    
    check_python_version()
    
    # Ask user which phases to install
    print("\nSelect installation phases:")
    print("1. Phase 1 only (Quick Wins - OpenBB, vectorbt)")
    print("2. Phase 1-2 (Strategy Enhancement)")
    print("3. Phase 1-3 (Full ML/AI)")
    print("4. All phases (Production)")
    print("5. Supporting libraries only")
    
    choice = input("\nEnter choice (1-5) [default: 1]: ").strip() or "1"
    
    phases_to_install = []
    if choice == "1":
        phases_to_install = ["Phase 1 - Quick Wins"]
    elif choice == "2":
        phases_to_install = ["Phase 1 - Quick Wins", "Phase 2 - Strategy Enhancement"]
    elif choice == "3":
        phases_to_install = ["Phase 1 - Quick Wins", "Phase 2 - Strategy Enhancement", "Phase 3 - ML/AI"]
    elif choice == "4":
        phases_to_install = list(PACKAGES.keys())
    elif choice == "5":
        phases_to_install = ["Supporting Libraries"]
    else:
        print("Invalid choice. Installing Phase 1 only.")
        phases_to_install = ["Phase 1 - Quick Wins"]
    
    # Install selected phases
    results = {}
    for phase in phases_to_install:
        if phase not in PACKAGES:
            continue
        print(f"\n{'='*60}")
        print(f"INSTALLING: {phase}")
        print('='*60)
        
        phase_results = []
        for package in PACKAGES[phase]:
            success = install_package(package, phase)
            phase_results.append((package, success))
        
        results[phase] = phase_results
    
    # Summary
    print("\n" + "="*60)
    print("INSTALLATION SUMMARY")
    print("="*60)
    
    for phase, phase_results in results.items():
        print(f"\n{phase}:")
        for package, success in phase_results:
            status = "✓" if success else "✗"
            print(f"  {status} {package}")
    
    # Verification
    if verify_installation():
        print("\n✓ Core packages verified successfully!")
    else:
        print("\n⚠ Some packages failed verification. Check errors above.")
    
    print("\nNext steps:")
    print("1. Review TRADING_TOOLS_INTEGRATION_PLAN.md")
    print("2. Run: python tools/test_trading_tools.py")
    print("3. Start with OpenBB integration: python tools/migrate_to_openbb.py")


if __name__ == "__main__":
    main()
