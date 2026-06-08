import pandas as pd
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "inputs"

logger.info(f"📁 Data Loader: BASE_DIR={BASE_DIR}")
logger.info(f"📁 Data Loader: INPUT_DIR={INPUT_DIR}")


def load_data():
    logger.info("\n" + "=" * 80)
    logger.info("🔄 load_data() starting...")
    logger.info("=" * 80)
    
    try:
        # Load payment behavior
        payment_path = INPUT_DIR / "payment_behavior.xlsx"
        logger.info(f"📂 Loading: {payment_path}")
        if not payment_path.exists():
            logger.error(f"❌ NOT FOUND: {payment_path}")
            raise FileNotFoundError(f"payment_behavior.xlsx not found at {payment_path}")
        payment = pd.read_excel(payment_path)
        logger.info(f"   ✅ Loaded: {len(payment)} rows, {list(payment.columns)}")
        
        # Load financial signals
        financial_path = INPUT_DIR / "financial_signal.xlsx"
        logger.info(f"📂 Loading: {financial_path}")
        if not financial_path.exists():
            logger.error(f"❌ NOT FOUND: {financial_path}")
            raise FileNotFoundError(f"financial_signal.xlsx not found at {financial_path}")
        financial = pd.read_excel(financial_path)
        logger.info(f"   ✅ Loaded: {len(financial)} rows, {list(financial.columns)}")
        
        # Load operational changes
        operational_path = INPUT_DIR / "operational_change.xlsx"
        logger.info(f"📂 Loading: {operational_path}")
        if not operational_path.exists():
            logger.error(f"❌ NOT FOUND: {operational_path}")
            raise FileNotFoundError(f"operational_change.xlsx not found at {operational_path}")
        operational = pd.read_excel(operational_path)
        logger.info(f"   ✅ Loaded: {len(operational)} rows, {list(operational.columns)}")
        
        # Load metadata (target)
        metadata_path = INPUT_DIR / "target.xlsx"
        logger.info(f"📂 Loading: {metadata_path}")
        if not metadata_path.exists():
            logger.error(f"❌ NOT FOUND: {metadata_path}")
            raise FileNotFoundError(f"target.xlsx not found at {metadata_path}")
        metadata = pd.read_excel(metadata_path)
        logger.info(f"   ✅ Loaded: {len(metadata)} rows, {list(metadata.columns)}")

        # Merge datasets
        logger.info("\n🔗 Merging datasets on 'hospital_name'...")
        df = payment.merge(financial, on="hospital_name")
        logger.info(f"   ✅ After payment + financial: {len(df)} rows, {len(df.columns)} columns")
        
        df = df.merge(operational, on="hospital_name")
        logger.info(f"   ✅ After + operational: {len(df)} rows, {len(df.columns)} columns")
        
        df = df.merge(metadata, on="hospital_name")
        logger.info(f"   ✅ After + metadata: {len(df)} rows, {len(df.columns)} columns")

        # Remove target if exists
        if "target" in df.columns:
            df = df.drop("target", axis=1)
            logger.info(f"   ⚠️  Dropped 'target' column: {len(df.columns)} columns remaining")

        logger.info(f"\n📊 Final DataFrame:")
        logger.info(f"   Shape: {len(df)} rows × {len(df.columns)} columns")
        logger.info(f"   Columns: {df.columns.tolist()}")
        logger.info("=" * 80)
        logger.info("✅ load_data() complete")
        logger.info("=" * 80 + "\n")
        
        return df
        
    except Exception as e:
        logger.error("=" * 80)
        logger.error("❌ load_data() FAILED")
        logger.error(f"Error: {str(e)}", exc_info=True)
        logger.error("=" * 80)
        raise