# MonsterLite Live Operations Runbook

## Daily Workflow (MLB Season)

### Morning Checklist (9:00 AM ET)

1. **System Health Check**
   - Verify Docker containers running
   - Check API health endpoint
   - Review overnight logs for errors

2. **Data Ingestion Verification**
   - Confirm yesterday's game results ingested
   - Verify odds feeds are active
   - Check for API rate limit warnings

3. **Run Daily Pipeline (Paper Mode)**
   - Execute pipeline with --mode paper
   - Review generated picks
   - Validate EV calculations

4. **Review Picks**
   - Open daily report
   - Check model drift alerts
   - Compare vs market consensus

### Pre-Game (2 hours before first pitch)

1. **Final Odds Check**
   - Compare model probabilities vs current lines
   - Identify line movements greater than 5 cents
   - Flag steam moves

2. **Injury/Lineup Updates**
   - Verify starting pitchers confirmed
   - Check for late scratches
   - Update lineup features if needed

3. **Execute Bets (If Production Mode)**
   - Run pipeline with --mode production
   - Place bets via sportsbook APIs
   - Log all transactions

### Post-Game (After last game ends)

1. **Settlement**
   - Ingest final box scores
   - Mark bets as Win/Loss/Push
   - Update bankroll tracking

2. **Performance Review**
   - Calculate daily P&L
   - Analyze CLV capture
   - Check model calibration

3. **Logging**
   - Archive daily logs
   - Update monitoring dashboards

## Emergency Procedures

### Model Drift Detected
1. Pause automated betting immediately
2. Run backtest on recent 30-day window
3. If degradation confirmed:
   - Switch to fallback model (simple Elo)
   - Trigger retraining pipeline
   - Investigate data quality issues

### API Failures
1. Check status pages for providers
2. Switch to backup data source
3. If prolonged outage:
   - Use cached features
   - Reduce bet sizing by 50 percent
   - Document missing data impact

### Database Issues
1. Check disk space
2. Verify connections via docker logs
3. Restore from latest backup if needed

## Key Commands Reference

View live predictions: curl http://localhost:8000/predictions/today
Check model health: curl http://localhost:8000/models/health
Force model retraining: python main.py phase-6 --retrain --force
Export betting ledger: python scripts/export_ledger.py --month YYYY-MM
Monitor real-time logs: docker-compose logs -f inference

## Contact Escalation

System Alerts: monsterlite-alerts Slack channel
Model Issues: Lead Quantitative Researcher
Data Problems: Data Engineering Team
Betting Ops: Trading Desk Manager

Version 1.0
