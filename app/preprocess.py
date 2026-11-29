"""
preprocess.py
-------------
Cleans raw ticket text so the machine-learning model gets consistent input.
Raw tickets are messy (mixed case, URLs, punctuation, extra spaces).
This module normalises them into clean, lowercase text.
"""

import re


def clean_text(text: str) -> str:
    """
    Clean a single piece of ticket text.

    Steps:
      1. Handle missing/non-string input safely.
      2. Lowercase everything.
      3. Remove URLs and email addresses (they add noise, not meaning).
      4. Remove anything that isn't a letter or a space.
      5. Collapse multiple spaces into one and trim the ends.
    """
    # 1. If the value is missing (None, NaN) or not text, return an empty string.
    if not isinstance(text, str):
        return ""

    # 2. Lowercase so "VPN" and "vpn" are treated as the same word.
    text = text.lower()

    # 3. Remove URLs (http://..., www....) and email addresses.
    text = re.sub(r"http\S+|www\.\S+", " ", text)
    text = re.sub(r"\S+@\S+", " ", text)

    # 4. Keep only letters and spaces; drop numbers, punctuation, symbols.
    text = re.sub(r"[^a-z\s]", " ", text)

    # 5. Collapse runs of whitespace into a single space, and strip the ends.
    text = re.sub(r"\s+", " ", text).strip()

    return text


def combine_fields(subject: str, body: str) -> str:
    """
    Join a ticket's subject and body into one cleaned string.
    This single string is what we feed the model.
    """
    cleaned_subject = clean_text(subject)
    cleaned_body = clean_text(body)
    return f"{cleaned_subject} {cleaned_body}".strip()


# --- Quick manual test ---
# Runs only when you execute this file directly: `python app/preprocess.py`
# It does NOT run when another file imports from here.
if __name__ == "__main__":
    sample_subject = "Cannot connect to company VPN!!!"
    sample_body = "The VPN client keeps timing out. See http://portal.local for details."
    print("Original subject:", sample_subject)
    print("Original body:   ", sample_body)
    print("Cleaned combined:", combine_fields(sample_subject, sample_body))