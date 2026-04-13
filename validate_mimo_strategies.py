"""
MIMO Baby Strategies Validation Report
Generated: 2026-04-12T19:30:00-04:00
Scope: 100 New Baby Strategies Across 6 Asset Classes
"""

import os
import sys
import importlib.util


def validate_strategy_file(filepath):
    """Validate a single strategy file"""
    try:
        # Extract module name and class name
        rel_path = filepath.replace("\\", "/").replace(
            "C:/findtorontoevents_antigravity.ca/.kilo/worktrees/stump-cycle/", ""
        )
        module_name = rel_path.replace("/", ".").replace(".py", "")

        # Load the module
        spec = importlib.util.spec_from_file_location(module_name, filepath)
        if spec is None or spec.loader is None:
            return {
                "file": os.path.basename(filepath),
                "status": "FAILED",
                "error": "Could not load module spec",
            }
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Find the main strategy class (not Signal dataclass)
        strategy_class = None
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                hasattr(attr, "__module__")
                and attr.__module__ == module_name
                and hasattr(attr, "name")
                and hasattr(attr, "asset_class")
                and hasattr(attr, "timeframe")
                and attr_name != "Signal"
            ):
                strategy_class = attr
                break

        if strategy_class:
            instance = strategy_class()
            return {
                "file": os.path.basename(filepath),
                "class": strategy_class.__name__,
                "name": instance.name,
                "asset_class": instance.asset_class,
                "timeframe": instance.timeframe,
                "status": "SUCCESS",
            }
        else:
            return {
                "file": os.path.basename(filepath),
                "status": "FAILED",
                "error": "Could not find strategy class",
            }

    except Exception as e:
        return {"file": os.path.basename(filepath), "status": "FAILED", "error": str(e)}


def main():
    print("=== MIMO Baby Strategies Validation Report ===\n")

    directories = [
        "baby_strategies_mimo/crypto",
        "baby_strategies_mimo/forex",
        "baby_strategies_mimo/equities",
        "baby_strategies_mimo/commodities",
        "baby_strategies_mimo/futures",
        "baby_strategies_mimo/cross_asset",
    ]

    total_strategies = 0
    successful_strategies = 0
    failed_strategies = []

    for directory in directories:
        print(f"[{directory.upper()}]")
        if os.path.exists(directory):
            files = [f for f in os.listdir(directory) if f.endswith(".py")]
            total_strategies += len(files)

            for file in sorted(files):
                filepath = os.path.join(directory, file)
                result = validate_strategy_file(filepath)

                if result["status"] == "SUCCESS":
                    successful_strategies += 1
                    print(
                        f"  SUCCESS: {result['file']} | {result['asset_class']} | {result['timeframe']}"
                    )
                else:
                    failed_strategies.append(result)
                    print(f"  FAILED: {result['file']} | ERROR: {result['error']}")
        else:
            print("  Directory not found")
        print()

    print("=== SUMMARY ===")
    print(f"Total Strategies: {total_strategies}")
    print(f"Successful: {successful_strategies}")
    print(f"Failed: {len(failed_strategies)}")

    if failed_strategies:
        print("\nFailed Strategies:")
        for fail in failed_strategies:
            print(f"  - {fail['file']}: {fail['error']}")

    success_rate = (
        (successful_strategies / total_strategies * 100) if total_strategies > 0 else 0
    )
    print(".1f")


if __name__ == "__main__":
    main()
