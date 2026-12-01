
import duckdb
import subprocess
import sys
import time
from pathlib import Path
from getpass import getpass

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

# Original local database
LOCAL_DB = Path(
    "/Users/kim/Desktop/School/Fall26/445/project/Final-Project/data/insider.duckdb"
)

# Project folder
PROJECT_DIR = Path(__file__).resolve().parent

# Separate Python environments
PYTHON_20 = PROJECT_DIR / "venv_duckdb2" / "bin" / "python"

# MotherDuck destination
REMOTE_DB = "insider_trade"

# Keep exports in the data folder
EXPORT_PARENT = LOCAL_DB.parent / "motherduck_exports"

# --------------------------------------------------
# CHECK FILES AND ENVIRONMENTS
# --------------------------------------------------

if not LOCAL_DB.exists():
    sys.exit(f"Database not found: {LOCAL_DB}")

if not PYTHON_20.exists():
    sys.exit(f"DuckDB 2.0 environment not found: {PYTHON_20}")

if not EXPORT_PARENT.exists():
    EXPORT_PARENT.mkdir(parents=True)

# Confirm this script is running with DuckDB 1.5.6
if duckdb.__version__ != "1.5.6":
    sys.exit(
        f"This script must run with DuckDB 1.5.6. "
        f"Current version: {duckdb.__version__}"
    )

# Create a unique export folder so existing exports
# are never overwritten.
EXPORT_DIR = EXPORT_PARENT / time.strftime(
    "export_%Y%m%d_%H%M%S"
)

# --------------------------------------------------
# STEP 1: EXPORT USING DUCKDB 2.0.0
# --------------------------------------------------

print("\n" + "=" * 60)
print("STEP 1: EXPORTING LOCAL DATABASE")
print("=" * 60)

export_code = r'''
import duckdb
import sys
from pathlib import Path

db_path = Path(sys.argv[1])
export_path = Path(sys.argv[2])

print("DuckDB version:", duckdb.__version__)

if duckdb.__version__ != "2.0.0":
    raise RuntimeError("Export environment must use DuckDB 2.0.0")

print("Opening local database read-only...")

con = duckdb.connect(str(db_path), read_only=True)

try:
    print("Exporting database to Parquet...")
    path_sql = str(export_path).replace("'", "''")

    con.execute(
        f"EXPORT DATABASE '{path_sql}' (FORMAT parquet)"
    )

    print("Local export completed.")

finally:
    con.close()
'''

try:
    subprocess.run(
        [
            str(PYTHON_20),
            "-c",
            export_code,
            str(LOCAL_DB),
            str(EXPORT_DIR)
        ],
        check=True
    )

except subprocess.CalledProcessError:
    sys.exit("\nERROR: Local database export failed.")

# --------------------------------------------------
# STEP 2: CONNECT TO MOTHERDUCK
# --------------------------------------------------

print("\n" + "=" * 60)
print("STEP 2: CONNECTING TO MOTHERDUCK")
print("=" * 60)

token = getpass("Enter your MotherDuck access token: ")

try:
    con = duckdb.connect(
        "md:",
        config={"motherduck_token": token}
    )

    print("Connected to MotherDuck.")

except Exception as e:
    sys.exit(f"\nMotherDuck connection failed: {e}")

# --------------------------------------------------
# STEP 3: OPEN CLOUD DATABASE
# --------------------------------------------------

try:
    print(f"\nConnecting to existing MotherDuck database: {REMOTE_DB}")

    con.execute(f'USE "{REMOTE_DB}"')

    print(f"Using existing database: {REMOTE_DB}")

except Exception as e:
    con.close()
    sys.exit(f"\nCould not access {REMOTE_DB}: {e}")
# --------------------------------------------------
# STEP 4: IMPORT EXPORTED DATA
# --------------------------------------------------

print("\n" + "=" * 60)
print("STEP 3: IMPORTING DATA INTO MOTHERDUCK")
print("=" * 60)

try:
    export_sql = str(EXPORT_DIR).replace("'", "''")

    con.execute(
        f"IMPORT DATABASE '{export_sql}'"
    )

    print("\nImport completed successfully.")

    # --------------------------------------------------
    # STEP 5: VERIFY TABLES
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("STEP 4: VERIFYING MOTHERDUCK TABLES")
    print("=" * 60)

    tables = con.execute("SHOW TABLES").fetchall()

    for table in tables:
        print("  ", table[0])

    print(f"\nTotal tables imported: {len(tables)}")

    if not tables:
        print("WARNING: No tables were found.")

    print("\nTRANSFER FINISHED")
    print(f"MotherDuck database: {REMOTE_DB}")
    print(f"Local export retained at: {EXPORT_DIR}")

finally:
    con.close()
