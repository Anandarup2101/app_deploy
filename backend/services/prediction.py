import pickle
import pandas as pd
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "risk_model_bundle.pkl"

logger.info(f"📁 Prediction: BASE_DIR={BASE_DIR}")
logger.info(f"📁 Prediction: MODEL_PATH={MODEL_PATH}")
logger.info(f"   📂 Model exists: {MODEL_PATH.exists()}")

logger.info("\n🤖 Loading prediction model...")
try:
    with open(MODEL_PATH, "rb") as f:
        bundle = pickle.load(f)
    
    model = bundle["model"]
    threshold = bundle["threshold"]
    features = bundle["features"]
    
    logger.info(f"   ✅ Model loaded successfully")
    logger.info(f"   📊 Features required: {features}")
    logger.info(f"   ⚠️  Threshold: {threshold}")
except Exception as e:
    logger.error(f"   ❌ Failed to load model: {str(e)}", exc_info=True)
    raise


def run_prediction(df):
    logger.info("\n" + "=" * 80)
    logger.info("🔮 run_prediction() starting...")
    logger.info("=" * 80)
    
    try:
        # Check for missing features
        missing = set(features) - set(df.columns)
        if missing:
            logger.error(f"❌ Missing features: {missing}")
            raise ValueError(f"Missing features: {missing}")
        
        logger.info(f"✅ All required features present: {len(features)} features")
        
        # Run predictions
        X = df[features]
        logger.info(f"📊 Feature matrix: {X.shape}")
        
        probs = model.predict_proba(X)[:, 1]
        logger.info(f"   ✅ Predictions generated for {len(probs)} samples")

        # Calculate risk score
        df["risk_score"] = probs * 100
        logger.info(f"   ✅ Risk scores: min={df['risk_score'].min():.2f}, max={df['risk_score'].max():.2f}, mean={df['risk_score'].mean():.2f}")
        
        # Risk flag
        df["risk_flag"] = (probs >= threshold).astype(int)
        at_risk = int(df['risk_flag'].sum())
        logger.info(f"   ⚠️  Hospitals at risk (score >= {threshold:.2f}): {at_risk} / {len(df)}")

        # Risk tier
        df["risk_tier"] = pd.cut(
            df["risk_score"],
            bins=[0, 40, 55, 70, 100],
            labels=["Low", "Medium", "High", "Critical"],
            include_lowest=True
        ).astype(str)
        
        tier_counts = df["risk_tier"].value_counts().to_dict()
        logger.info(f"   📈 Risk tier distribution: {tier_counts}")
        
        logger.info("=" * 80)
        logger.info(f"✅ run_prediction() complete: {len(df)} hospitals")
        logger.info("=" * 80 + "\n")

        return df
        
    except Exception as e:
        logger.error("=" * 80)
        logger.error("❌ run_prediction() FAILED")
        logger.error(f"Error: {str(e)}", exc_info=True)
        logger.error("=" * 80)
        raise