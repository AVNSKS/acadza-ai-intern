# Acadza AI Intern Assignment — Student Recommender System

## Overview

This project is a FastAPI-based recommender system built for Acadza, an EdTech platform for JEE and NEET students. The system analyzes a student's past performance across multiple sessions and recommends what to study next — step by step — using the DOST framework (Dynamic Optimized Study Tasks).

---

## My Approach to the Build Task

When I first looked at the data, I realized this wasn't just a simple CRUD API. The goal was to genuinely understand a student's learning pattern and give them a personalized study plan — not just a generic list of topics.

### How I Analyzed Student Data

I started by looking at what information was actually useful from each session:
- **Marks scored** — to understand performance per chapter
- **Chapters covered** — to track what was practiced and when
- **Time taken vs duration** — to detect if the student is running out of time
- **Skipped questions** — to detect avoidance patterns
- **Completion status** — to see if students are finishing tests or giving up

From this, I built the `/analyze` endpoint that computes:
- Chapter-wise average scores
- Weak chapters (below 50%), medium (50–70%), strong (above 70%)
- Performance trend (improving or declining based on first vs latest session)
- Total skipped questions and overtime sessions

### How I Decided Which DOSTs to Recommend

I followed a logical learning cycle:

1. **Weak chapters → concept first** — if a student is scoring below 50%, they need theory before practice. Jumping to questions without understanding concepts wastes time.

2. **Weak chapters → practiceAssignment** — after concepts, targeted practice with specific question IDs from the question bank to reinforce learning.

3. **Stale chapters → revision** — if a student hasn't practiced a chapter in their last 3 sessions, it's likely they've forgotten it. A revision DOST prevents this.

4. **Medium chapters → formula** — students scoring 50–70% often just need a formula refresh. A quick formula DOST can push them from average to strong.

5. **Overtime sessions → speedRace** — if a student consistently exceeds the test duration, speed is the issue. A competitive timed drill helps.

6. **High skip count → pickingPower** — skipping questions is often a sign of MCQ anxiety. Teaching elimination strategy directly addresses this.

7. **Strong chapters → practiceTest** — students strong in certain topics should validate that strength with a full mock test.

This ordering is intentional — it goes from foundational (concept) to application (practice) to validation (mock test), which mirrors how effective studying actually works.

---

## Handling the Messy Marks Field

The marks field was inconsistently formatted across sessions. I encountered four different formats:

- `"68/100"` — fraction format
- `"+52 -8"` — positive/negative marking format
- `"34/75 (45.3%)"` — fraction with percentage in brackets
- `72` — plain number

I wrote a `parse_marks()` function that handles all four cases using string parsing and regex. The key assumptions I made:

- For `"+52 -8"` format, I treat it as raw score (52 - 8 = 44) not as a percentage, since total marks aren't given
- For `"34/75 (45.3%)"`, I use the fraction (34/75) and ignore the percentage in brackets since it's redundant
- For plain numbers, I treat them as raw scores
- If parsing fails for any reason, I return `None` and skip that session from calculations — I don't want bad data corrupting the analysis

---

## Debug Process

The buggy file `debug/recommender_buggy.py` implements a cosine similarity-based question recommender. It ran without any errors, which made finding the bug harder.

### What the File Does

It builds feature vectors for students (based on weakness scores) and questions (based on topic and difficulty), then uses cosine similarity to match students to the most relevant questions.

### How I Found the Bug

I first ran the file mentally and noticed something suspicious — all three students (Arjun, Priya, Rahul) had very different weakness profiles. Arjun was weak in Physics, Priya in Chemistry, Rahul in Maths. If the recommender was working correctly, they should get completely different recommendations.

I traced through the `recommend()` function line by line and found the bug in these two lines:

```python
# BUGGY
profile_norm = np.linalg.norm(cohort_baseline)        # wrong variable
student_profile = cohort_baseline / (profile_norm + 1e-10)  # overwrites student profile!
```

The code correctly computed `student_profile = student_matrix[student_idx] - cohort_baseline` — the student's unique gap from the average. But then it immediately **threw that away** by:
1. Computing the norm of `cohort_baseline` (the average) instead of `student_profile`
2. Overwriting `student_profile` with the normalized `cohort_baseline`

So every student ended up being compared against the same cohort average profile, resulting in identical recommendations for everyone.

### The Fix

```python
# FIXED
profile_norm = np.linalg.norm(student_profile)        # correct variable
student_profile = student_profile / (profile_norm + 1e-10)  # keeps personalized profile
```

I verified the fix by running both versions and checking the output:
- **Buggy:** All 3 students got `physical_chemistry` questions — 10/10 overlap
- **Fixed:** Arjun got `mechanics`, Priya got `organic_chemistry`, Rahul got `algebra` — 0/10 overlap

This is exactly what should happen given their weakness profiles.

### Why It's Designed to Fool

The bug is subtle because:
- The variable names look correct at a glance (`student_profile`, `profile_norm`)
- The code structure looks right (normalize → similarity → rank)
- It runs without errors
- The comment even says "Normalize the adjusted profile to unit length" — which is the right intention, just wrong implementation

---

## Project Structure

```
acadza-recommender/
├── main.py                  — FastAPI application
├── requirements.txt         — dependencies
|--sample_output.py
├── data/
│   ├── student_performance.json
│   ├── question_bank.json
│   └── dost_config.json
├── debug/
│   ├── recommender_buggy.py
│   └── recommender_fixed.py
└── sample_outputs/          — analyze + recommend for all 10 students
```

---

## Setup Instructions

```bash
# Create the vertual enivernoment 
uv venv

# activate the virtual enivernoment
soruce .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the API
uvicorn main:app --reload

# Open docs
http://localhost:8000/docs
```

---

## What I'd Improve Given More Time

1. **Better marks normalization** — use the question bank's total marks for each session to normalize scores more accurately instead of treating raw numbers as raw scores.

2. **Session recency weighting** — recent sessions should matter more than older ones. A student who was weak in thermodynamics 2 months ago but recently scored 80% shouldn't still be getting thermodynamics concepts recommended.

3. **Cross-subject balance** — right now, if a student is weak in 5 Physics chapters, all 7 steps might be Physics. I'd add logic to ensure the plan covers all three subjects (Physics, Chemistry, Maths) proportionally.

4. **DOST config integration** — the `dost_config.json` has parameters for each DOST type (duration, question count, etc.) that I haven't fully utilized. Each recommendation step should include the actual config parameters for that DOST.

5. **Difficulty progression** — for practice assignments, questions should be ordered by difficulty (easy → medium → hard) based on the student's current level, not just topic match.

---

## Dependencies

```
fastapi
uvicorn
numpy
scikit-learn
request
```
