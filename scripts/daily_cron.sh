#!/bin/bash
# MonsterLite Daily Cron Job
# Runs every morning at 9 AM ET during MLB season

set -e

LOG_FILE="/var/log/monsterlite/daily_run.log"
DATE_TODAY=$(date +%Y-%m-%d)
PROJECT_DIR="/workspace"

echo "=== MonsterLite Daily Run: $DATE_TODAY ===" | tee -a $LOG_FILE

cd $PROJECT_DIR

# Step 1: Health Check
echo "Checking system health..." | tee -a $LOG_FILE
docker-compose ps || { echo "Docker containers not running!" | tee -a $LOG_FILE; exit 1; }

# Step 2: Run Pipeline in Paper Mode first
echo "Running pipeline in paper mode..." | tee -a $LOG_FILE
python scripts/run_live_mlb.py --date $DATE_TODAY --mode paper 2>&1 | tee -a $LOG_FILE

# Step 3: Generate Report Summary
REPORT_FILE="$PROJECT_DIR/data/reports/daily_report_$DATE_TODAY.md"
if [ -f "$REPORT_FILE" ]; then
    echo "Daily report generated successfully" | tee -a $LOG_FILE
    cat $REPORT_FILE | tee -a $LOG_FILE
else
    echo "Warning: No report generated" | tee -a $LOG_FILE
fi

# Step 4: Optional - Run in Production Mode (uncomment for live betting)
# echo "Running pipeline in production mode..." | tee -a $LOG_FILE
# python scripts/run_live_mlb.py --date $DATE_TODAY --mode production 2>&1 | tee -a $LOG_FILE

echo "=== Daily Run Complete ===" | tee -a $LOG_FILE
