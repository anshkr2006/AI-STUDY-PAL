import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from collections import Counter

# First time run kar rahe ho to yeh download karega
nltk.download('punkt')
nltk.download('stopwords')

# -----------------------------
# STEP 1: Sample Student Feedback
# -----------------------------

feedback = """
The student studies regularly and completes assignments on time.
However, concentration during lectures needs improvement.
Attendance is good but exam performance can improve with more practice.
"""

# -----------------------------
# STEP 2: Tokenization
# -----------------------------

tokens = word_tokenize(feedback.lower())

# -----------------------------
# STEP 3: Remove Stopwords
# -----------------------------

stop_words = set(stopwords.words("english"))
filtered_words = [word for word in tokens if word.isalpha() and word not in stop_words]

# -----------------------------
# STEP 4: Keyword Frequency
# -----------------------------

word_freq = Counter(filtered_words)

print("Important Keywords:\n")
for word, freq in word_freq.most_common(10):
    print(word, ":", freq)