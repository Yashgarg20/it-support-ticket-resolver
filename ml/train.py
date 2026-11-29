"""
train.py
--------
Trains the ticket classifier and saves it to disk.

Pipeline:
  raw ticket text  ->  TF-IDF (text to numbers)  ->  Logistic Regression  ->  category

Run it from the project root with:
    python ml/train.py
"""

import os
import sys

import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, accuracy_score

# Make the project root importable so "from app.preprocess import ..." works
# no matter which folder you run the script from.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from app.preprocess import combine_fields  # noqa: E402

# Absolute paths, built from the project root, so the script works from anywhere.
DATA_PATH = os.path.join(ROOT, "data", "sample_tickets.csv")
MODEL_DIR = os.path.join(ROOT, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "ticket_classifier.joblib")


def load_data(path: str) -> pd.DataFrame:
    """Load the CSV and build one clean 'text' column from subject + body."""
    df = pd.read_csv(path)
    # Apply our cleaner to every row, combining subject and body.
    df["text"] = df.apply(
        lambda row: combine_fields(row["subject"], row["body"]), axis=1
    )
    return df


def build_model() -> Pipeline:
    """
    Build the model as a Pipeline so the text-to-numbers step and the
    classifier are saved and used together as one object.
    """
    return Pipeline([
        # Step 1: turn text into TF-IDF numbers.
        # ngram_range=(1, 2) means it looks at single words AND word pairs
        # (e.g. "database" and "database connection"), which captures more meaning.
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1)),
        # Step 2: the classifier. max_iter is raised so it fully converges.
        ("clf", LogisticRegression(max_iter=1000)),
    ])


def main():
    print("Loading data from:", DATA_PATH)
    df = load_data(DATA_PATH)
    print(f"Loaded {len(df)} tickets across {df['category'].nunique()} categories.\n")

    X = df["text"]          # the input: cleaned ticket text
    y = df["category"]      # the answer: the correct label

    # Split into training and testing sets.
    # stratify=y keeps the category balance the same in both sets.
    # random_state=42 makes the split reproducible (same result every run).
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"Training on {len(X_train)} tickets, testing on {len(X_test)}.\n")

    model = build_model()
    model.fit(X_train, y_train)   # <-- this is the actual "learning" step

    # Evaluate on the tickets the model has NEVER seen.
    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)
    print(f"Accuracy on unseen tickets: {accuracy:.0%}\n")
    print("Detailed report (precision / recall per category):")
    print(classification_report(y_test, predictions))

    # Save the trained pipeline to disk so we never have to retrain to use it.
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print("Model saved to:", MODEL_PATH)


if __name__ == "__main__":
    main()