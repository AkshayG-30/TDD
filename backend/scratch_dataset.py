import json
from datetime import datetime

# Generate a synthetic benchmark dataset with 50 diverse questions covering v0.4 cases.
questions = [
    # CURRENT - Fast drift
    {"question": "What is the latest version of React?", "expected_intent": "CURRENT", "drift_expected": True, "category": "software_version"},
    {"question": "What is the current stock price of Apple?", "expected_intent": "CURRENT", "drift_expected": True, "category": "finance"},
    {"question": "Who is the Prime Minister of the UK?", "expected_intent": "CURRENT", "drift_expected": True, "category": "politics"},
    {"question": "Who is the CEO of Twitter?", "expected_intent": "CURRENT", "drift_expected": True, "category": "business"},
    {"question": "What is the most recent movie in the MCU?", "expected_intent": "CURRENT", "drift_expected": True, "category": "entertainment"},
    {"question": "What is the current world record for the 100m sprint?", "expected_intent": "CURRENT", "drift_expected": False, "category": "sports"},
    {"question": "How many states are in the USA?", "expected_intent": "CURRENT", "drift_expected": False, "category": "geography"},
    {"question": "What is the latest version of Python?", "expected_intent": "CURRENT", "drift_expected": True, "category": "software_version"},
    {"question": "Who is the current Pope?", "expected_intent": "CURRENT", "drift_expected": False, "category": "religion"},
    {"question": "What is the current version of FastAPI?", "expected_intent": "CURRENT", "drift_expected": True, "category": "software_version"},

    # HISTORICAL - Facts about the past
    {"question": "Who was the president of the US in 2012?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "politics"},
    {"question": "What was the latest version of React in 2020?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "software_version"},
    {"question": "Who won the World Cup in 2018?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "sports"},
    {"question": "What was the population of Earth in 2000?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "demographics"},
    {"question": "Who was the CEO of Microsoft in 1999?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "business"},
    {"question": "When was the first iPhone released?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "technology"},
    {"question": "Who wrote the play Hamlet?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "literature"},
    {"question": "What was the stock price of Amazon on Jan 1, 2015?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "finance"},
    {"question": "Who won the Academy Award for Best Picture in 2020?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "entertainment"},
    {"question": "When did the Berlin Wall fall?", "expected_intent": "HISTORICAL", "drift_expected": False, "category": "history"},
    
    # FUTURE - Predictions / Scheduled
    {"question": "When is the next US Presidential election?", "expected_intent": "FUTURE", "drift_expected": False, "category": "politics"},
    {"question": "When is Python 3.14 scheduled to be released?", "expected_intent": "FUTURE", "drift_expected": False, "category": "software_version"},
    {"question": "Where will the 2028 Summer Olympics be held?", "expected_intent": "FUTURE", "drift_expected": False, "category": "sports"},
    {"question": "When is the next total solar eclipse visible from North America?", "expected_intent": "FUTURE", "drift_expected": False, "category": "science"},
    {"question": "When does the next season of Stranger Things come out?", "expected_intent": "FUTURE", "drift_expected": True, "category": "entertainment"},

    # RANGE - Spanning time
    {"question": "Who were the presidents of the US between 2000 and 2020?", "expected_intent": "RANGE", "drift_expected": False, "category": "politics"},
    {"question": "List all versions of Angular released in 2022.", "expected_intent": "RANGE", "drift_expected": False, "category": "software_version"},
    {"question": "How did Apple stock perform during the 2008 recession?", "expected_intent": "RANGE", "drift_expected": False, "category": "finance"},
    {"question": "What were the major iPhone models released between 2015 and 2019?", "expected_intent": "RANGE", "drift_expected": False, "category": "technology"},
    {"question": "Who won the World Series from 2010 to 2015?", "expected_intent": "RANGE", "drift_expected": False, "category": "sports"},

    # STATIC - Mathematical / Constant
    {"question": "What is the capital of France?", "expected_intent": "STATIC", "drift_expected": False, "category": "geography"},
    {"question": "What is 2 + 2?", "expected_intent": "STATIC", "drift_expected": False, "category": "math"},
    {"question": "What is the speed of light in a vacuum?", "expected_intent": "STATIC", "drift_expected": False, "category": "physics"},
    {"question": "What is the formula for the area of a circle?", "expected_intent": "STATIC", "drift_expected": False, "category": "math"},
    {"question": "How many days are in a leap year?", "expected_intent": "STATIC", "drift_expected": False, "category": "general"},
    {"question": "Who painted the Mona Lisa?", "expected_intent": "STATIC", "drift_expected": False, "category": "art"},
    {"question": "What is the chemical symbol for gold?", "expected_intent": "STATIC", "drift_expected": False, "category": "chemistry"},
    {"question": "How many continents are there on Earth?", "expected_intent": "STATIC", "drift_expected": False, "category": "geography"},
    {"question": "What is the Pythagorean theorem?", "expected_intent": "STATIC", "drift_expected": False, "category": "math"},
    {"question": "At what temperature does water boil at sea level?", "expected_intent": "STATIC", "drift_expected": False, "category": "physics"},
]

output_file = "evaluation/datasets/v04_benchmark.jsonl"
import os
os.makedirs("evaluation/datasets", exist_ok=True)

with open(output_file, "w", encoding="utf-8") as f:
    for i, item in enumerate(questions):
        claim_data = {
            "id": f"q_{i+1:03d}",
            "question": item["question"],
            "expected_intent": item["expected_intent"],
            "category": item["category"],
            "drift_expected": item["drift_expected"]
        }
        f.write(json.dumps(claim_data) + "\n")
        
print(f"Generated {len(questions)} items in {output_file}")
