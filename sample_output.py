import requests
import json
import os

os.makedirs("sample_outputs", exist_ok=True)

# Get all student IDs
students = requests.get("http://localhost:8000/students").json()["student_ids"]

for sid in students:
    # Analyze
    analyze = requests.post(f"http://localhost:8000/analyze/{sid}").json()
    with open(f"sample_outputs/{sid}_analyze.json", "w") as f:
        json.dump(analyze, f, indent=2)

    # Recommend
    recommend = requests.post(f"http://localhost:8000/recommend/{sid}").json()
    with open(f"sample_outputs/{sid}_recommend.json", "w") as f:
        json.dump(recommend, f, indent=2)

    print(f"✅ {sid} done")

print("All sample outputs saved!")