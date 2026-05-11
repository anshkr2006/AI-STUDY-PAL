import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# -----------------------------
# STEP 1: Create Dataset
# -----------------------------

data = {
    "study_hours": [2, 3, 5, 7, 1, 4, 6, 8, 2.5, 3.5],
    "sleep_hours": [6, 7, 5, 6, 8, 7, 6, 5, 7, 6],
    "previous_score": [50, 60, 65, 80, 45, 70, 75, 85, 55, 68],
    "attendance": [70, 80, 75, 90, 60, 85, 88, 92, 72, 78]
}

df = pd.DataFrame(data)

print("Original Dataset:\n")
print(df)

# -----------------------------
# STEP 2: Data Cleaning
# -----------------------------

df.dropna(inplace=True)   # Remove missing values
df = df[df["study_hours"] >= 0]  # Remove invalid entries

print("\nCleaned Dataset:\n")
print(df)

# -----------------------------
# STEP 3: Create Target Variable
# -----------------------------

df["final_score"] = (
    df["previous_score"] * 0.4 +
    df["study_hours"] * 5 +
    df["sleep_hours"] * 2 +
    df["attendance"] * 0.3
)

print("\nDataset with Final Score:\n")
print(df)

# -----------------------------
# STEP 4: Visualization
# -----------------------------

plt.figure(figsize=(8,5))
plt.scatter(df["study_hours"], df["final_score"])
plt.xlabel("Study Hours")
plt.ylabel("Final Score")
plt.title("Study Hours vs Final Score")
plt.show()