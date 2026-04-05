from fastapi import FastAPI, HTTPException
import json
import re
from datetime import date, datetime

app = FastAPI(title="Acadza Student Recommender")

# Load data
with open('./data/student_performance.json') as f:
    students_data = json.load(f)

with open('./data/question_bank.json') as f:
    question_bank = json.load(f)

with open('./data/dost_config.json') as f:
    dost_config = json.load(f)

# ── Helpers ──────────────────────────────────────────────────────────────────

def days_since(date_str):
    try:
        session_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (date.today() - session_date).days
    except:
        return 999

def parse_marks(marks_raw):
    try:
        marks = str(marks_raw).strip()
        if '/' in marks:
            parts = marks.split('/')[0:2]
            scored = float(parts[0].split()[-1])
            total = float(parts[1].split()[0])
            return (scored / total) * 100
        elif '+' in marks and '-' in marks:
            pos = float(marks.split('+')[1].split('-')[0])
            neg = float(marks.split('-')[1].split()[0])
            return pos - neg
        else:
            return float(''.join(filter(lambda x: x.isdigit() or x == '.', marks)))
    except:
        return None

def get_question_id(q):
    qid = q.get("_id", "")
    if isinstance(qid, dict):
        return qid.get("$oid", "")
    return str(qid)

def get_questions_for_chapter(chapter, limit=3):
    results = []
    for q in question_bank:
        topic = str(q.get("topic", "")).lower()
        subject = str(q.get("subject", "")).lower()
        if chapter.lower() in topic or chapter.lower() in subject:
            qid = get_question_id(q)
            if qid and q.get("difficulty") is not None:
                results.append(qid)
        if len(results) >= limit:
            break
    return results

# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/")
def home():
    return {"message": "Acadza Recommender API is running!"}

@app.get("/students")
def list_students():
    ids = sorted(set(s.get("student_id") for s in students_data if s.get("student_id")))
    return {"student_ids": ids, "total": len(ids)}

@app.post("/analyze/{student_id}")
def analyze(student_id: str):
    student_sessions = [s for s in students_data if s.get("student_id") == student_id]
    if not student_sessions:
        raise HTTPException(status_code=404, detail="Student not found")

    chapters = {}
    total_skipped = 0
    overtime_count = 0
    scores_over_time = []

    for session in student_sessions:
        score = parse_marks(session.get("marks", 0))
        if score is not None:
            scores_over_time.append({"date": session.get("date"), "score": score})

        for chapter in session.get("chapters", []):
            if chapter not in chapters:
                chapters[chapter] = []
            if score:
                chapters[chapter].append(score)

        total_skipped += session.get("skipped", 0)
        tm = session.get("time_taken_minutes")
        dur = session.get("duration_minutes")
        if tm and dur and tm > dur:
            overtime_count += 1

    chapter_avg = {ch: round(sum(v)/len(v), 2) if v else 0 for ch, v in chapters.items()}
    weak = [ch for ch, avg in chapter_avg.items() if avg < 50]
    strong = [ch for ch, avg in chapter_avg.items() if avg >= 70]
    medium = [ch for ch, avg in chapter_avg.items() if 50 <= avg < 70]

    sorted_scores = sorted(scores_over_time, key=lambda x: x["date"])
    if len(sorted_scores) >= 2:
        trend = "improving" if sorted_scores[-1]["score"] > sorted_scores[0]["score"] else "declining"
    else:
        trend = "insufficient data"

    return {
        "student_id": student_id,
        "total_sessions": len(student_sessions),
        "performance_trend": trend,
        "chapter_scores": chapter_avg,
        "weak_chapters": weak,
        "medium_chapters": medium,
        "strong_chapters": strong,
        "total_questions_skipped": total_skipped,
        "overtime_sessions": overtime_count
    }

@app.post("/recommend/{student_id}")
def recommend(student_id: str):
    sessions = [s for s in students_data if s.get("student_id") == student_id]
    if not sessions:
        raise HTTPException(status_code=404, detail=f"Student {student_id} not found")

    analysis = analyze(student_id)
    weak = analysis["weak_chapters"]
    medium = analysis["medium_chapters"]
    strong = analysis["strong_chapters"]
    trend = analysis["performance_trend"]
    skipped = analysis["total_questions_skipped"]
    overtime = analysis["overtime_sessions"]

    steps = []
    step_num = 1

    for ch in weak[:2]:
        steps.append({
            "step": step_num, "dost_type": "concept", "chapter": ch,
            "priority": "high",
            "reason": f"Score below 50% in {ch} — master concepts first.",
            "message": f"Let's build your foundation in {ch}! "
        })
        step_num += 1

    for ch in weak[:2]:
        qids = get_questions_for_chapter(ch)
        steps.append({
            "step": step_num, "dost_type": "practiceAssignment", "chapter": ch,
            "priority": "high", "question_ids": qids,
            "reason": f"Apply concepts in {ch} with focused practice.",
            "message": f"Time to practice {ch}! "
        })
        step_num += 1

    sorted_sessions = sorted(sessions, key=lambda x: x.get("date", ""), reverse=True)
    seen_recently = set()
    for s in sorted_sessions[:3]:
        seen_recently.update(s.get("chapters", []))
    stale = [ch for ch in analysis["chapter_scores"] if ch not in seen_recently and ch not in weak]
    for ch in stale[:1]:
        steps.append({
            "step": step_num, "dost_type": "revision", "chapter": ch,
            "priority": "medium",
            "reason": f"Haven't touched {ch} recently — revise before you forget!",
            "message": f"Quick revision of {ch}! "
        })
        step_num += 1

    for ch in medium[:1]:
        steps.append({
            "step": step_num, "dost_type": "formula", "chapter": ch,
            "priority": "medium",
            "reason": f"Revising formulas in {ch} can quickly boost your score.",
            "message": f"Brush up key formulas for {ch}! "
        })
        step_num += 1

    if overtime > 1:
        steps.append({
            "step": step_num, "dost_type": "speedRace", "priority": "high",
            "reason": f"You exceeded time in {overtime} sessions — need more speed!",
            "message": "Race against the clock! ⚡"
        })
        step_num += 1

    if skipped > 5:
        steps.append({
            "step": step_num, "dost_type": "pickingPower", "priority": "medium",
            "reason": f"You skipped {skipped} questions — learn elimination strategy.",
            "message": "Stop leaving marks on the table! "
        })
        step_num += 1

    if strong:
        steps.append({
            "step": step_num, "dost_type": "practiceTest", "chapters": strong[:2],
            "priority": "low",
            "reason": f"Strong in {', '.join(strong[:2])} — validate with a full test.",
            "message": "You're ready — take the mock test! "
        })
        step_num += 1

    return {
        "student_id": student_id,
        "performance_trend": trend,
        "total_steps": len(steps),
        "recommendation_plan": steps
    }

@app.get("/question/{question_id}")
def get_question(question_id: str):
    for q in question_bank:
        qid = get_question_id(q)
        if qid == question_id:
            q_type = q.get("questionType", "scq")
            content = q.get(q_type, q.get("scq", q.get("integerQuestion", {})))
            raw_text = content.get("question", "") if content else ""
            plain = re.sub(r"<[^>]+>", " ", raw_text).strip()
            return {
                "question_id": question_id,
                "subject": q.get("subject"),
                "topic": q.get("topic"),
                "subtopic": q.get("subtopic"),
                "difficulty": q.get("difficulty"),
                "type": q_type,
                "question_preview": plain[:200],
                "answer": content.get("answer") if content else None
            }
    raise HTTPException(status_code=404, detail="Question not found")

@app.get("/leaderboard")
def leaderboard():
    student_ids = sorted(set(s.get("student_id") for s in students_data if s.get("student_id")))
    rankings = []

    for sid in student_ids:
        sessions = [s for s in students_data if s.get("student_id") == sid]
        scores = [parse_marks(s.get("marks", 0)) for s in sessions]
        scores = [sc for sc in scores if sc is not None]

        avg_score = round(sum(scores)/len(scores), 2) if scores else 0
        completion = round(sum(1 for s in sessions if s.get("completed"))/len(sessions)*100, 2)
        total_skipped = sum(s.get("skipped", 0) for s in sessions)

        skip_score = max(0, 100 - total_skipped * 2)
        final_score = round(0.6*avg_score + 0.3*completion + 0.1*skip_score, 2)

        analysis = analyze(sid)
        rankings.append({
            "student_id": sid,
            "score": final_score,
            "avg_marks_pct": avg_score,
            "completion_rate": completion,
            "strong_chapters": analysis["strong_chapters"],
            "weak_chapters": analysis["weak_chapters"],
            "focus_area": analysis["weak_chapters"][0] if analysis["weak_chapters"] else "Maintain performance"
        })

    rankings.sort(key=lambda x: x["score"], reverse=True)
    for i, r in enumerate(rankings, 1):
        r["rank"] = i

    return {"leaderboard": rankings, "total_students": len(rankings)}