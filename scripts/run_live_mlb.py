#!/usr/bin/env python3
"""
MonsterLite Live Execution Script for MLB
-----------------------------------------
Orchestrates the daily pipeline:
1. Ingest latest games/odds (Incremental)
2. Clean & Validate
3. Engineer Features (Leakage-Protected)
4. Run Ensemble Inference
5. Calculate Expected Value (EV)
6. Store Predictions & Serve via API

Usage:
    python scripts/run_live_mlb.py --date 2024-05-20 --mode production
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from monsterlite.config import Config
from ingestion.pipeline import IngestionPipeline
from cleaning.cleaner import DataCleaner
from features.engine import FeatureEngine
from inference.api import PredictionService
from market.ev_calculator import EVCalculator
from database.models import SessionLocal, Game, Prediction
from monitoring.logger import get_logger

# Initialize Logger
logger = get_logger("live_execution")

def run_live_pipeline(target_date: str, mode: str = "production"):
    """
    Execute the full MonsterLite pipeline for a specific date.
    
    Args:
        target_date: Date string 'YYYY-MM-DD'
        mode: 'backtest' or 'production'
    """
    config = Config()
    session = SessionLocal()
    
    logger.info(f"Starting MonsterLite Live Pipeline for {target_date}")
    logger.info(f"Mode: {mode} | Sport: MLB")

    try:
        # --- PHASE 1: INCREMENTAL INGESTION ---
        logger.info("Phase 1: Ingesting Data...")
        ingestor = IngestionPipeline(sport="mlb")
        
        # Ingest up to yesterday's results (for feature validation)
        last_valid_date = (datetime.strptime(target_date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        ingestor.run_season_incremental(season=datetime.strptime(target_date, "%Y-%m-%d").year, end_date=last_valid_date)
        
        # Ingest today's schedule and current odds
        ingestor.fetch_daily_schedule(date=target_date)
        ingestor.fetch_current_odds(date=target_date)
        logger.info("Data Ingestion Complete")

        # --- PHASE 2: CLEANING ---
        logger.info("Phase 2: Cleaning Data...")
        cleaner = DataCleaner(sport="mlb")
        cleaner.clean_recent_games(end_date=last_valid_date)
        cleaner.validate_schema()
        logger.info("Data Cleaning Complete")

        # --- PHASE 3: FEATURE ENGINEERING ---
        logger.info("Phase 3: Engineering Features...")
        fe = FeatureEngine(sport="mlb")
        # Generate features for today's games using only data available before today
        features_df = fe.generate_daily_features(date=target_date)
        if features_df.empty:
            logger.warning("No features generated. Check data availability.")
            return
        logger.info(f"Features Generated: {len(features_df)} games")

        # --- PHASE 4-11: INFERENCE (Ensemble + Calibration) ---
        logger.info("Phase 4-11: Running Model Inference...")
        predictor = PredictionService(config=config)
        
        # Load latest models (Ensemble + Calibrators)
        predictor.load_models(model_version="latest")
        
        # Generate predictions
        predictions = predictor.predict_batch(features_df)
        logger.info(f"Predictions Generated: {len(predictions)} rows")

        # --- PHASE 9: EXPECTED VALUE CALCULATION ---
        logger.info("Phase 9: Calculating Expected Value...")
        ev_calc = EVCalculator(session=session)
        
        opportunities = []
        for pred in predictions:
            # Fetch live odds for this game
            odds = ev_calc.get_live_odds(game_id=pred['game_id'], date=target_date)
            if not odds:
                continue
                
            # Calculate EV for Moneyline, Spread, Total
            ev_results = ev_calc.calculate_ev(
                model_prob=pred['probability'],
                market_odds=odds,
                outcome=pred['prediction']
            )
            
            if ev_results['ev'] > config.min_ev_threshold:
                opportunities.append({
                    "game_id": pred['game_id'],
                    "market": pred['market'],
                    "selection": pred['prediction'],
                    "model_prob": pred['probability'],
                    "implied_prob": ev_results['implied_prob'],
                    "ev_percent": ev_results['ev'],
                    "kelly_fraction": ev_results['kelly'],
                    "confidence": pred['confidence']
                })
        
        logger.info(f"Found {len(opportunities)} Positive EV Opportunities")

        # --- STORAGE & REPORTING ---
        logger.info("Storing Results...")
        for opp in opportunities:
            pred_record = Prediction(
                game_id=opp['game_id'],
                model_version=predictor.model_version,
                market=opp['market'],
                selection=opp['selection'],
                probability=opp['model_prob'],
                ev=opp['ev_percent'],
                kelly_stake=opp['kelly_fraction'],
                created_at=datetime.now()
            )
            session.add(pred_record)
        session.commit()

        # Generate Daily Report
        report_path = Path(config.data_dir) / "reports" / f"daily_report_{target_date}.md"
        generate_daily_report(opportunities, report_path)
        
        logger.info(f"Pipeline Complete. Report saved to {report_path}")
        logger.info("Top Picks:")
        for i, opp in enumerate(sorted(opportunities, key=lambda x: x['ev_percent'], reverse=True)[:3]):
            logger.info(f"   {i+1}. {opp['selection']} ({opp['ev_percent']:.2%} EV)")

    except Exception as e:
        logger.error(f"Pipeline Failed: {str(e)}", exc_info=True)
        raise
    finally:
        session.close()

def generate_daily_report(opportunities: list, path: Path):
    """Generate a Markdown report for the day's picks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w') as f:
        f.write("# MonsterLite Daily MLB Report\n\n")
        f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d')}\n")
        f.write(f"**Total Opportunities:** {len(opportunities)}\n\n")
        
        if not opportunities:
            f.write("No positive EV bets found today.\n")
            return

        f.write("| Game | Market | Pick | Model Prob | Implied Prob | EV % | Kelly Stake |\n")
        f.write("|------|--------|------|------------|--------------|------|-------------|\n")
        
        sorted_opp = sorted(opportunities, key=lambda x: x['ev_percent'], reverse=True)
        for opp in sorted_opp:
            f.write(f"| {opp['game_id']} | {opp['market']} | {opp['selection']} | "
                    f"{opp['model_prob']:.2%} | {opp['implied_prob']:.2%} | "
                    f"{opp['ev_percent']:.2%} | {opp['kelly_fraction']:.2%} |\n")
        
        f.write("\n---\n*Generated by MonsterLite v1.0*\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run MonsterLite Live Pipeline")
    parser.add_argument("--date", type=str, default=datetime.now().strftime("%Y-%m-%d"), help="Target date (YYYY-MM-DD)")
    parser.add_argument("--mode", type=str, default="production", choices=["production", "paper"], help="Execution mode")
    
    args = parser.parse_args()
    
    run_live_pipeline(args.date, args.mode)
