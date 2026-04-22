#!/usr/bin/env python3
"""Install optional trading-tool dependencies used by local bridge scripts.

This script is intentionally conservative:
- installs `openbb` and `vectorbt` from PyPI
- skips direct FinGPT installation because the current public path is repo/API-first,
  not a stable one-line PyPI dependency for this workspace
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(cmd, description):
    """Run a shell command and handle errors."""
    print(f"Installing {description}...")
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✓ {description} installed successfully")
            return True
        else:
            print(f"✗ Failed to install {description}")
            print(f"Error: {result.stderr}")
            return False
    except Exception as e:
        print(f"✗ Error installing {description}: {e}")
        return False

def main():
    """Main installation function."""
    print("=" * 60)
    print("TRADING TOOLS INTEGRATION - PHASE 1 INSTALLATION")
    print("=" * 60)
    
    # Check if we're in a virtual environment
    if not hasattr(sys, 'real_prefix') and not (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("⚠️  Not running in a virtual environment. Recommended to use venv.")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            print("Installation cancelled.")
            return
    
    # Install the current OpenBB package.
    success = run_command(
        "pip install openbb",
        "OpenBB"
    )
    
    # Install vectorbt
    success &= run_command(
        "pip install vectorbt",
        "vectorbt"
    )
    
    # Additional dependencies for optimal performance
    success &= run_command(
        "pip install pandas numpy scipy matplotlib seaborn",
        "data science dependencies"
    )
    
    if success:
        print("\n" + "=" * 60)
        print("✓ ALL PACKAGES INSTALLED SUCCESSFULLY")
        print("=" * 60)
        print("FinGPT note: use the official GitHub/API workflow when you pick a concrete model path.")
        print("\nNext steps:")
        print("1. Run: python tools/test_trading_tools.py")
        print("2. Review the integration plan: TRADING_TOOLS_INTEGRATION_PLAN.md")
        print("3. Begin Phase 1 implementation")
    else:
        print("\n" + "=" * 60)
        print("✗ SOME INSTALLATIONS FAILED")
        print("=" * 60)
        print("Check the errors above and try manual installation:")
        print("pip install openbb vectorbt")
        print("FinGPT: install from the official repo/API path once you choose a runtime model.")

if __name__ == "__main__":
    main()
