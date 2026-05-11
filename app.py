from flask import Flask, render_template, request, redirect, session, flash
import re
import pickle

app = Flask(__name__)
app.secret_key = "secret123"

# ================= LOAD MODEL =================
model = pickle.load(open("model.pkl", "rb"))

# Temporary in-memory users
users = {}

# ================= AUTH ROUTES =================

@app.route("/")
def home():
    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email")
    password = request.form.get("password")
    remember = request.form.get("remember")

    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        flash("Invalid Email Format")
        return redirect("/")

    if email in users and users[email] == password:
        session["user"] = email
        session["chat_history"] = []   # reset chat on login
        if remember:
            session.permanent = True
        return redirect("/dashboard")

    flash("Invalid Credentials")
    return redirect("/")


@app.route("/signup")
def signup_page():
    return render_template("signup.html")


@app.route("/signup", methods=["POST"])
def signup():
    email = request.form.get("email")
    password = request.form.get("password")

    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        flash("Invalid Email Format")
        return redirect("/signup")

    users[email] = password
    flash("Account Created Successfully!")
    return redirect("/")


@app.route("/forgot")
def forgot_page():
    return render_template("forgot.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ================= MAIN PAGES =================
@app.route("/home")
def home_page():
    if "user" in session:
        return render_template("home.html")
    return redirect("/")

@app.route("/dashboard")
def dashboard():
    if "user" in session:
        return render_template("dashboard.html")
    return redirect("/")


@app.route("/profile")
def profile():
    if "user" in session:
        return render_template("profile.html")
    return redirect("/")


@app.route("/settings")
def settings():
    if "user" in session:
        return render_template("settings.html")
    return redirect("/")


# ================= CHAT PAGE =================

@app.route("/chatpage")
def chat_page():
    if "user" not in session:
        return redirect("/")

    if "chat_history" not in session:
        session["chat_history"] = []

    return render_template("chat.html", history=session["chat_history"])


@app.route("/chat", methods=["POST"])
def chat():
    if "user" not in session:
        return "Login Required"

    message = request.form.get("message")

    if not message:
        return ""

    reply = "Tell me more 😊"

    msg = message.lower()

    if msg in ["hi", "hello", "hey"]:
        reply = "Hi there 👋 How can I help you today?"
    elif "motivate" in msg:
        reply = "Consistency beats motivation. Keep pushing forward 💪"
    elif any(word in msg for word in ["exam", "test", "preparation"]):
        reply = "Focus on past papers, revise weak areas, and practice daily."
    elif any(word in msg for word in ["python", "ml", "flask", "code"]):
        reply = "Break the problem into small modules and debug step by step."
    elif any(word in msg for word in ["sad", "stress", "anxiety", "tired"]):
        reply = "Take a short break, breathe deeply. Progress takes time."

    # Save chat history
    if "chat_history" not in session:
        session["chat_history"] = []

    session["chat_history"].append(("You", message))
    session["chat_history"].append(("AI", reply))
    session.modified = True

    return reply


# ================= ML PREDICTION =================

@app.route("/predict", methods=["POST"])
def predict():
    if "user" not in session:
        return redirect("/")

    study = float(request.form.get("study_hours"))
    sleep = float(request.form.get("sleep_hours"))
    prev = float(request.form.get("previous_score"))
    attend = float(request.form.get("attendance"))

    prediction = model.predict([[study, sleep, prev, attend]])

    score = (prev * 0.5 + study * 1.2 + sleep * 2 + attend * 0.4)
    score = max(0, min(score, 100))

    if score >= 80:
        level = "🟢 SAFE ZONE"
    elif score >= 65:
        level = "🟡 MODERATE RISK"
    else:
        level = "🔴 HIGH RISK"

    if study < 15:
        difficulty = "Easy Level Quiz"
    elif study < 30:
        difficulty = "Medium Level Quiz"
    else:
        difficulty = "Hard Level Quiz"

    if score < 65:
        plan = "Increase study hours and focus on weak subjects."
    elif score < 80:
        plan = "Maintain consistency and revise regularly."
    else:
        plan = "Excellent! Start solving advanced level questions."

    result = "LIKELY TO SCORE HIGH 🎓" if prediction[0] == 1 else "NEEDS IMPROVEMENT 📚"

    return render_template(
        "result.html",
        result=result,
        score=round(score, 2),
        level=level,
        difficulty=difficulty,
        plan=plan
    )


# ================= STUDY PLAN GENERATOR =================

@app.route("/generate_plan", methods=["POST"])
def generate_plan():
    if "user" not in session:
        return redirect("/")

    subjects = request.form.get("subjects").split(",")
    hours = float(request.form.get("hours"))

    per_subject = round(hours / len(subjects), 2)

    plan = {}
    for sub in subjects:
        plan[sub.strip()] = per_subject

    # Use existing result page instead of missing template
    return render_template("result.html", plan=plan)

@app.route("/generate_quiz", methods=["POST"])
def generate_quiz():
    if "user" not in session:
        return redirect("/")

    subject = request.form.get("subject")
    difficulty = request.form.get("difficulty")

    quiz = []

    if difficulty == "easy":
        quiz = [
            f"What is basic concept of {subject}?",
            f"Define one important law in {subject}.",
            f"Explain fundamentals of {subject}."
        ]
    elif difficulty == "medium":
        quiz = [
            f"Solve intermediate problem in {subject}.",
            f"Explain application of {subject}.",
            f"Describe advanced concept in {subject}."
        ]
    else:
        quiz = [
            f"Solve complex numerical in {subject}.",
            f"Explain advanced theory of {subject}.",
            f"Analyze case study in {subject}."
        ]

    return render_template("quiz_result.html", quiz=quiz, subject=subject)

# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=True)