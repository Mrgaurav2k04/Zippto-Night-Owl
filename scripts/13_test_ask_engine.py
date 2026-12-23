from pathlib import Path
import sys
import numpy as np


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(

    0,

    str(ROOT / "dashboard")

)

from components.ask_engine import answer_question


DATA_DIR = ROOT / "dashboard" / "data"


questions = [

    "How many night orders were delivered?",

    "What is the night contribution margin per order?",

    "Which city has the worst night margin?",

    "What is the night repeat rate in Bengaluru?",

    "How many night orders did Mumbai receive?",

    "What is the night AOV in week 1?",

    "Did free delivery increase demand?",

    "Forecast night demand for the next four weeks",

    "Which city is closest to break-even?",

    "Do night customers order more during the day?",

    "How many duplicate rows were removed?",

    "Which delivery policy performs best?",

    "What is the weather tomorrow?"

]


for i, question in enumerate(questions, 1):

    print("\n" + "=" * 70)

    print(f"QUESTION {i}")

    print("=" * 70)

    print(question)

    result = answer_question(

        DATA_DIR,

        question

    )

    print("\nANSWER:")

    print(

        result["answer"].replace("**", "")

    )

    print("\nSCOPE:")

    print(result["scope"])

    print("\nSOURCE:")

    print(result["source"])

    print("\nEVIDENCE:")

    print(

        result["evidence"]

        .head(5)

        .round(4)

        .to_string(index=False)

    )


# ==========================================================
# AUTOMATED ACCURACY CHECKS
# ==========================================================

print("\n" + "=" * 70)

print("AUTOMATED VALIDATION")

print("=" * 70)


checks = [

    (
        "How many night orders were delivered?",

        29343
    ),

    (
        "What is the night AOV?",

        475.08
    ),

    (
        "What is the night contribution margin?",

        -21.52
    ),

    (
        "What is the night repeat rate?",

        85.72
    ),

    (
        "What is the night refund rate?",

        2.72
    ),

    (
        "How many night orders did Mumbai receive?",

        8973
    )

]


for question, expected in checks:

    result = answer_question(

        DATA_DIR,

        question

    )

    actual = result["evidence"].iloc[0]["value"]

    assert np.isclose(

        actual,

        expected,

        atol=0.01,

        rtol=0

    ), (

        f"Failed: {question}. "

        f"Expected {expected}, got {actual}"

    )

    print(f"PASSED: {question}")


# Out-of-domain question validation

unknown = answer_question(

    DATA_DIR,

    "What is the weather tomorrow?"

)

assert unknown["evidence"].empty

print("PASSED: Unsupported question handling")

print("\nALL ASK ENGINE VALIDATION CHECKS PASSED")