import pandas as pd
import numpy as np
import pickle
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression

# Create Larger Dataset
data = {
    "study_hours": np.random.uniform(1, 10, 200),
    "sleep_hours": np.random.uniform(4, 9, 200),
    "previous_score": np.random.uniform(40, 95, 200),
    "attendance": np.random.uniform(50, 100, 200)
}

df = pd.DataFrame(data)

# Create Final Score
df["final_score"] = (
    df["previous_score"] * 0.5 +          # last exam important
    df["study_hours"] * 1.5 +            # weekly effort
    df["sleep_hours"] * 2 +              # health impact
    df["attendance"] * 0.4               # discipline factor
)
# Balanced Target
df["result"] = df["final_score"].apply(lambda x: 1 if x >= 70 else 0)

X = df[["study_hours", "sleep_hours", "previous_score", "attendance"]]
y = df["result"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

model = LogisticRegression()
model.fit(X_train, y_train)

print("Model Accuracy:", model.score(X_test, y_test))

# Save Model
pickle.dump(model, open("model.pkl", "wb"))
print("Model saved successfully!")