# Folder where the JSON files will live
DATA_DIR = "data"

EXPIRY_ALERT_DAYS = (30, 15, 7)

CLAIM_WINDOW_DAYS = 30

REMINDER_DAYS = 2

ESCALATION_DAYS = 5

REQUEST_EXPIRY_DAYS = 14

ALERT_LOG_FILE = "alerts.log"

# Percentages of a token budget at which an alert is raised
TOKEN_ALERT_THRESHOLDS = (50, 80, 100)
# An AI seat with no usage for this many days is flagged for reclaim
IDLE_SEAT_DAYS = 30

# A user is "heavy" when usage is above this factor times the average of
# the other users in the same department, and at least this many others have usage
HEAVY_USER_FACTOR = 3
HEAVY_USER_MIN_OTHERS = 2

# Monthly reimbursement limit per employee and category (edit as policy changes)
CLAIM_CATEGORY_MONTHLY_LIMITS = {
    "SOFTWARE": 5000,
    "HARDWARE": 50000,
    "AI_SUBSCRIPTION": 1500,
    "PERIPHERALS": 5000,
    "OTHERS": 2000,
}
