import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
import pickle

data = {
    "study_hours": [1, 2, 3, 4, 5, 6, 7, 8],
    "sleep_hours": [8, 7, 6, 6, 5, 5, 4, 4],
    "previous_score": [40, 45, 50, 55, 60, 65, 70, 75],
    "attendance": [60, 65, 70, 75, 80, 85, 90, 95],
    "final_score": [42, 48, 55, 60, 68, 72, 80, 88]
}

df = pd.DataFrame(data)

X = df[["study_hours", "sleep_hours", "previous_score", "attendance"]]
y = df["final_score"]

model = LinearRegression()
model.fit(X, y)

with open("model.pkl", "wb") as f:
    pickle.dump(model, f)

print("Model trained and saved successfully 🚀")