"""
classifier.py
-------------
Loads the trained model and predicts the category of a ticket.

train.py creates the model; this module uses it. It exposes one main
function, predict(), that the backend and frontend both call.
"""

import os
import joblib

from app.preprocess import combine_fields

# Path to the model file that train.py saved.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(ROOT, "models", "ticket_classifier.joblib")

# Load the model ONCE when this module is first imported, and reuse it.
# Loading from disk is slow; doing it on every prediction would be wasteful.
_model = None


def load_model():
    """
    Load the trained pipeline from disk, caching it in memory.
    Raises a clear error if the model file doesn't exist yet.
    """
    global _model
    if _model is None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"No trained model found at {MODEL_PATH}. "
                "Run 'python ml/train.py' first to create it."
            )
        _model = joblib.load(MODEL_PATH)
    return _model


def predict(subject: str, body: str) -> dict:
    """
    Predict the category of a ticket.

    Returns a dictionary:
      {
        "category":   the predicted category (string),
        "confidence": how sure the model is, 0.0 to 1.0 (float)
      }
    """
    model = load_model()

    # Clean and combine the text exactly as we did during training.
    text = combine_fields(subject, body)

    # predict() gives the single best category.
    category = model.predict([text])[0]

    # predict_proba() gives a probability for EVERY category.
    # The confidence is the highest of those probabilities.
    probabilities = model.predict_proba([text])[0]
    confidence = float(max(probabilities))

    return {
        "category": category,
        "confidence": round(confidence, 3),
    }


# --- Quick manual test ---
if __name__ == "__main__":
    examples = [
        ("Cannot connect to VPN", "The VPN client times out from home."),
        ("Forgot my password", "I need a password reset, the email never arrives."),
        ("Save button does nothing", "Clicking save does not store the record."),
    ]
    for subj, bod in examples:
        result = predict(subj, bod)
        print(f"{subj!r:40} -> {result['category']:10} ({result['confidence']:.0%})")