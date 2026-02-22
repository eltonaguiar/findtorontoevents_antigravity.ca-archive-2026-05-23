#!/usr/bin/env python3
"""
World-Class Crypto Prediction System — Main Entry Point
========================================================

Unified CLI for all system operations:
  - Training (full pipeline or selective)
  - Prediction (single, all, batch)
  - Research (multi-researcher framework)
  - Validation (model quality checks)
  - Deployment (package and export)
  - Monitoring (status, health, metrics)

Usage:
  python -m ml_crypto_predictor [COMMAND] [OPTIONS]

Commands:
  train              Train all models (30 pairs × 5 TFs × 4 variants)
  predict            Generate predictions for all pairs
  research           Run multi-researcher academic framework
  validate           Validate trained models
  serve              Start inference API server
  status             Show system status
  dashboard          Export dashboard data
  deploy             Package models for production deployment

Examples:
  python -m ml_crypto_predictor train --quick
  python -m ml_crypto_predictor predict --all --timeframes 1h,4h
  python -m ml_crypto_predictor research --all --quick
  python -m ml_crypto_predictor validate --all
  python -m ml_crypto_predictor serve --port 8000
"""

import sys
import argparse
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def cmd_train(args):
    """Train models using enhanced ML pipeline."""
    print("[TRAIN] Starting training pipeline...")
    
    from ml_crypto_predictor.enhanced_models.main import main as enhanced_main
    
    # Map arguments to enhanced_models commands
    if args.quick:
        mode = "train-quick"
    elif args.full:
        mode = "full"
    else:
        mode = "train"
    
    # Simulate command line args
    original_argv = sys.argv
    sys.argv = ["python -m ml_crypto_predictor.enhanced_models.main", mode]
    
    try:
        enhanced_main()
    finally:
        sys.argv = original_argv
    
    print("[TRAIN] Training complete")
    return 0


def cmd_predict(args):
    """Generate predictions."""
    print("[PREDICT] Generating predictions...")
    
    if args.serve_api:
        # Start API server
        from ml_crypto_predictor.inference.api import app
        import uvicorn
        print(f"Starting API server on {args.host}:{args.port}")
        uvicorn.run(app, host=args.host, port=args.port)
        return 0
    
    # Use predictor
    from ml_crypto_predictor.inference.predictor import WorldClassPredictor
    
    predictor = WorldClassPredictor()
    
    if args.pair:
        # Single pair
        result = predictor.predict_single(args.pair, args.timeframe)
        if "error" in result:
            print(f"ERROR: {result['error']}")
            return 1
        
        predictor.print_summary({"active_picks": [result], "total_pairs_scanned": 1, "total_signals_found": 1})
        
        if args.export:
            predictor.export_dashboard({"active_picks": [result]}, Path(args.export))
    else:
        # All pairs
        from ml_crypto_predictor.enhanced_models.config import CRYPTO_PAIRS
        timeframes = args.timeframes.split(',')
        result = predictor.predict_all(
            CRYPTO_PAIRS,
            timeframes=timeframes,
            min_confidence=args.min_confidence
        )
        predictor.print_summary(result)
        
        if args.export:
            predictor.export_dashboard(result, Path(args.export))
    
    return 0


def cmd_research(args):
    """Run multi-researcher academic framework."""
    print("[RESEARCH] Starting research pipeline...")
    
    from ml_crypto_predictor.researchers.run_research import main as research_main
    
    # Build command line args for research runner
    research_args = []
    if args.all:
        research_args.append("--all")
    if args.quick:
        research_args.append("--quick")
    if args.researchers:
        research_args.append(f"--researchers={args.researchers}")
    if args.questions:
        research_args.append(f"--questions={args.questions}")
    if args.config:
        research_args.append(f"--config={args.config}")
    
    # Run research
    sys.argv = ["python -m ml_crypto_predictor.researchers.run_research"] + research_args
    try:
        return research_main()
    finally:
        # Restore argv
        sys.argv = [""]


def cmd_validate(args):
    """Validate models."""
    print("[VALIDATE] Running validation suite...")
    
    from ml_crypto_predictor.validation.validator import validate_all_models, ModelValidator
    
    if args.all:
        results = validate_all_models()
        # Summary already printed
        failed = sum(1 for r in results.values() if not r.passed)
        return 1 if failed > 0 else 0
    elif args.model:
        validator = ModelValidator()
        result = validator.validate_model(Path(args.model), "BTCUSDT", "1h")  # Would need to parse
        return 0 if result.passed else 1
    else:
        print("Please specify --all or --model")
        return 1


def cmd_serve(args):
    """Start inference API server."""
    print("[SERVE] Starting inference API...")
    
    try:
        from ml_crypto_predictor.inference.api import app
        import uvicorn
        
        print(f"Server starting on {args.host}:{args.port}")
        print("Endpoints:")
        print("  GET  /health")
        print("  GET  /predict/{pair}")
        print("  POST /predict/all")
        print("  GET  /top-picks")
        print("  GET  /regime")
        
        uvicorn.run(app, host=args.host, port=args.port)
        return 0
    except ImportError as e:
        print(f"ERROR: Missing dependencies: {e}")
        print("Install with: pip install fastapi uvicorn")
        return 1


def cmd_status(args):
    """Show system status."""
    print("\n" + "="*70)
    print("WORLD-CLASS CRYPTO PREDICTION SYSTEM — STATUS")
    print("="*70)
    
    # Check directories
    print("\n[Directories]")
    dirs = {
        "Models": PROJECT_ROOT / "ml_crypto_predictor" / "models",
        "Results": PROJECT_ROOT / "ml_crypto_predictor" / "results",
        "Research": PROJECT_ROOT / "ml_crypto_predictor" / "results" / "research",
        "Validation": PROJECT_ROOT / "ml_crypto_predictor" / "results" / "validation",
        "Data": PROJECT_ROOT / "ml_crypto_predictor" / "data",
    }
    
    for name, path in dirs.items():
        exists = path.exists()
        count = len(list(path.glob("*"))) if exists else 0
        print(f"  {name}: {'✓' if exists else '✗'} {path} ({count} files)")
    
    # Check models
    print("\n[Models]")
    models_dir = dirs["Models"]
    if models_dir.exists():
        model_files = [f for f in models_dir.glob("*.joblib") if not f.name.endswith("_scaler.joblib")]
        print(f"  Trained models: {len(model_files)}")
        
        # Group by pair/timeframe
        pairs = set()
        timeframes = set()
        for f in model_files:
            parts = f.stem.split('_')
            if len(parts) >= 2:
                pairs.add(parts[0])
                timeframes.add(parts[1])
        print(f"  Pairs: {len(pairs)}")
        print(f"  Timeframes: {len(timeframes)}")
    
    # Check research results
    print("\n[Research]")
    research_dir = dirs["Research"]
    if research_dir.exists():
        result_files = list(research_dir.rglob("*.json"))
        print(f"  Research results: {len(result_files)} files")
        
        # Check synthesis report
        synthesis = research_dir / "coordinator" / "synthesis_report.json"
        if synthesis.exists():
            import json
            with open(synthesis) as f:
                report = json.load(f)
            print(f"  Total questions: {report.get('total_questions', 0)}")
            print(f"  Completed: {report.get('completed', 0)}")
    
    # Check validation results
    print("\n[Validation]")
    validation_dir = dirs["Validation"]
    if validation_dir.exists():
        val_files = list(validation_dir.glob("*_validation.json"))
        print(f"  Validation reports: {len(val_files)}")
        
        if val_files:
            import json
            passed = 0
            for f in val_files:
                with open(f) as fh:
                    data = json.load(fh)
                    if data.get("passed", False):
                        passed += 1
            print(f"  Passed: {passed}/{len(val_files)}")
    
    # Check enhanced ML results
    print("\n[Enhanced ML]")
    enhanced_dir = PROJECT_ROOT / "ml_crypto_predictor" / "enhanced_models"
    summary = enhanced_dir / "results" / "training_summary.json"
    if summary.exists():
        import json
        with open(summary) as f:
            data = json.load(f)
        print(f"  Last training: {data.get('trained_at', 'Never')}")
        print(f"  Total models: {data.get('total_models', 0)}")
        print(f"  A/B Winner: {data.get('ab_test_winner', 'N/A')}")
    
    # Check dashboard data
    print("\n[Dashboard]")
    dashboard_dir = PROJECT_ROOT / "updates" / "data"
    if dashboard_dir.exists():
        files = list(dashboard_dir.glob("*.json"))
        print(f"  Dashboard data files: {len(files)}")
    
    print("\n" + "="*70)
    print(f"Status checked at: {datetime.now(timezone.utc).isoformat()}")
    print("="*70)
    
    return 0


def cmd_dashboard(args):
    """Export dashboard data."""
    print("[DASHBOARD] Exporting dashboard data...")
    
    # Run prediction
    from ml_crypto_predictor.inference.predictor import WorldClassPredictor
    predictor = WorldClassPredictor()
    
    from ml_crypto_predictor.enhanced_models.config import CRYPTO_PAIRS
    result = predictor.predict_all(CRYPTO_PAIRS, timeframes=["1h", "4h"])
    
    # Export
    output_path = Path(args.output) if args.output else PROJECT_ROOT / "updates" / "data" / "worldclass_predictions.json"
    predictor.export_dashboard(result, output_path)
    
    print(f"[DASHBOARD] Data exported to {output_path}")
    return 0


def cmd_deploy(args):
    """Package models for production deployment."""
    print("[DEPLOY] Packaging production models...")
    
    import shutil
    import json
    
    # Create deployment directory
    deploy_dir = PROJECT_ROOT / "deployment" / "models"
    if deploy_dir.exists():
        shutil.rmtree(deploy_dir)
    deploy_dir.mkdir(parents=True)
    
    # Copy best models (from A/B test winners)
    models_src = PROJECT_ROOT / "ml_crypto_predictor" / "models"
    ab_report_path = PROJECT_ROOT / "ml_crypto_predictor" / "enhanced_models" / "ab_tests" / "ab_test_report.json"
    
    if ab_report_path.exists():
        with open(ab_report_path) as f:
            ab_report = json.load(f)
        
        # Copy winner models
        copied = 0
        for pair_tf, info in ab_report.get("per_pair_results", {}).items():
            winner = info.get("winner")
            if winner:
                model_file = models_src / f"{pair_tf}_{winner}.joblib"
                if model_file.exists():
                    shutil.copy(model_file, deploy_dir)
                    copied += 1
                    print(f"  Copied: {model_file.name}")
        
        # Copy scalers
        scalers_copied = 0
        for pair_tf in ab_report.get("per_pair_results", {}).keys():
            scaler_file = models_src / f"{pair_tf}_scaler.joblib"
            if scaler_file.exists():
                shutil.copy(scaler_file, deploy_dir)
                scalers_copied += 1
        
        print(f"\nCopied {copied} winner models and {scalers_copied} scalers")
    else:
        # No A/B test yet, copy all models
        model_files = [f for f in models_src.glob("*.joblib") if not f.name.endswith("_scaler.joblib")]
        for f in model_files[:50]:  # Limit to 50
            shutil.copy(f, deploy_dir)
        print(f"Copied {len(model_files)} models (no A/B test results)")
    
    # Create manifest
    manifest = {
        "deployed_at": datetime.now(timezone.utc).isoformat(),
        "version": args.version or "1.0.0",
        "models": [],
        "total_size_bytes": 0,
    }
    
    total_size = 0
    for f in deploy_dir.glob("*.joblib"):
        size = f.stat().st_size
        total_size += size
        manifest["models"].append({
            "name": f.name,
            "size": size,
            "path": f"models/{f.name}",
        })
    
    manifest["total_size_bytes"] = total_size
    
    with open(deploy_dir / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    
    # Create deployment package
    package_name = f"crypto-models-{manifest['version']}.tar.gz"
    import tarfile
    with tarfile.open(package_name, "w:gz") as tar:
        tar.add(deploy_dir, arcname=".")
    
    print(f"\n✓ Deployment package created: {package_name}")
    print(f"  Total size: {total_size / 1024 / 1024:.1f} MB")
    print(f"  Models: {len(manifest['models'])}")
    
    return 0


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="World-Class Crypto Prediction System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Train
    train_parser = subparsers.add_parser("train", help="Train models")
    train_parser.add_argument("--quick", action="store_true", help="Quick training (fewer pairs)")
    train_parser.add_argument("--full", action="store_true", help="Full training (all pairs/timeframes)")
    
    # Predict
    predict_parser = subparsers.add_parser("predict", help="Generate predictions")
    predict_parser.add_argument("--pair", type=str, help="Specific pair (e.g., BTCUSDT)")
    predict_parser.add_argument("--timeframe", type=str, default="1h", help="Timeframe (default: 1h)")
    predict_parser.add_argument("--all", action="store_true", help="Predict all pairs")
    predict_parser.add_argument("--timeframes", type=str, default="1h", help="Comma-separated timeframes for --all")
    predict_parser.add_argument("--min-confidence", type=float, default=30.0, help="Minimum confidence threshold")
    predict_parser.add_argument("--export", type=str, help="Export JSON to path")
    predict_parser.add_argument("--serve-api", action="store_true", help="Start API server instead")
    predict_parser.add_argument("--host", type=str, default="0.0.0.0", help="API host (default: 0.0.0.0)")
    predict_parser.add_argument("--port", type=int, default=8000, help="API port (default: 8000)")
    
    # Research
    research_parser = subparsers.add_parser("research", help="Run multi-researcher framework")
    research_parser.add_argument("--all", action="store_true", help="Run all active researchers")
    research_parser.add_argument("--quick", action="store_true", help="Run only high-priority questions")
    research_parser.add_argument("--researchers", type=str, help="Comma-separated researcher IDs")
    research_parser.add_argument("--questions", type=str, help="Comma-separated question IDs")
    research_parser.add_argument("--config", type=str, help="Path to custom config file")
    
    # Validate
    validate_parser = subparsers.add_parser("validate", help="Validate models")
    validate_parser.add_argument("--all", action="store_true", help="Validate all models")
    validate_parser.add_argument("--model", type=str, help="Validate specific model file")
    
    # Serve
    serve_parser = subparsers.add_parser("serve", help="Start inference API server")
    serve_parser.add_argument("--host", type=str, default="0.0.0.0", help="Host (default: 0.0.0.0)")
    serve_parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    
    # Status
    status_parser = subparsers.add_parser("status", help="Show system status")
    
    # Dashboard
    dashboard_parser = subparsers.add_parser("dashboard", help="Export dashboard data")
    dashboard_parser.add_argument("--output", type=str, help="Output path")
    
    # Deploy
    deploy_parser = subparsers.add_parser("deploy", help="Package models for production")
    deploy_parser.add_argument("--version", type=str, default="1.0.0", help="Deployment version tag")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Route to command handler
    handlers = {
        "train": cmd_train,
        "predict": cmd_predict,
        "research": cmd_research,
        "validate": cmd_validate,
        "serve": cmd_serve,
        "status": cmd_status,
        "dashboard": cmd_dashboard,
        "deploy": cmd_deploy,
    }
    
    handler = handlers.get(args.command)
    if not handler:
        print(f"Unknown command: {args.command}")
        return 1
    
    try:
        return handler(args)
    except KeyboardInterrupt:
        print(f"\n[Interrupted] {args.command}")
        return 130
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
