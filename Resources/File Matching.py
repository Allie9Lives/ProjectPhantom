##########################################
# Course Matcher
#
# PURPOSE:
# Compares any course syllabus against
# MAT 260 CALCULUS I at the University
# of Tampa.
#
# MAT 260 is ALWAYS the reference course.
# Only comparison_course needs to change.
##########################################


##########################################
# FILES
##########################################

# FIXED REFERENCE COURSE
# Do NOT change this when comparing other courses.

reference_course = "MAT 260 CALCULUS I UTAMPA.txt"


# VARIABLE COMPARISON COURSE
# Change ONLY this filename when you want
# to evaluate another syllabus.

comparison_course = "Florida Southwestern State College MAC 2233.txt"


##########################################
# CORE MAT 260 COMPETENCIES
##########################################

# These competencies are based on the
# MAT 260 syllabus.
#
# They remain FIXED regardless of which
# course is being compared to MAT 260.

core_concepts = {

    "Limits": [
        "limit",
        "limits"
    ],

    "Continuity": [
        "continuity",
        "continuous",
        "discontinuous"
    ],

    "Differentiation": [
        "derivative",
        "derivatives",
        "differentiation"
    ],

    "Derivative Applications": [
        "related rates",
        "optimization",
        "extrema",
        "analysis of curves",
        "curve sketching"
    ],

    "Integration": [
        "integral",
        "integrals",
        "definite integral",
        "indefinite integral",
        "basic integration"
    ],

    "Substitution": [
        "substitution"
    ],

    "Fundamental Theorem of Calculus": [
        "fundamental theorem of calculus"
    ],

    "Algebraic Functions": [
        "polynomials",
        "algebraic functions"
    ],

    "Trigonometric Functions": [
        "trigonometric functions",
        "trigonometric"
    ],

    "Exponential Functions": [
        "exponential functions",
        "exponential"
    ],

    "Logarithmic Functions": [
        "logarithmic functions",
        "logarithmic"
    ]
}


##########################################
# ADDITIONAL TOPICS
##########################################

# These are topics that are NOT required
# for the core MAT 260 match but may appear
# in the comparison course.
#
# These remain useful regardless of which
# course is being compared.

additional_concepts = {

    "Mean Value Theorem": [
        "mean value theorem"
    ],

    "Intermediate Value Theorem": [
        "intermediate value theorem"
    ],

    "Logarithmic Differentiation": [
        "logarithmic differentiation"
    ],

    "Implicit Differentiation": [
        "implicit differentiation",
        "implicit form"
    ],

    "Differentiation Rules": [
        "sum rule",
        "sum rules",
        "product rule",
        "product rules",
        "quotient rule",
        "quotient rules",
        "chain rule",
        "chain rules"
    ],

    "Critical Numbers": [
        "critical numbers"
    ],

    "Inflection Points": [
        "inflection points"
    ],

    "Area": [
        "area"
    ]
}


##########################################
# READ FILES
##########################################

def get_file_text(filename):
    """
    Reads an entire text file and converts
    everything to lowercase.
    """

    with open(filename, "r", encoding="utf-8") as f:
        return f.read().lower()


reference_text = get_file_text(reference_course)
comparison_text = get_file_text(comparison_course)


##########################################
# FIND TERMS
##########################################

def find_terms(search_terms, text):
    """
    Returns every search term that appears
    in the supplied text.
    """

    return [
        term for term in search_terms
        if term.lower() in text
    ]


##########################################
# CLASSIFY MATCH
##########################################

def classify_match(concept, reference_terms, comparison_terms):

    # No evidence in the reference course
    if not reference_terms:
        return "Not Found in MAT 260"

    # No evidence in comparison course
    if not comparison_terms:
        return "Not Found in Comparison Course"

    # Check whether the exact same term appears
    # in both syllabi.

    common_terms = set(reference_terms).intersection(
        set(comparison_terms)
    )

    if common_terms:
        return "Direct Match"

    # Algebraic terminology may differ while
    # referring to the same broad competency.

    if concept == "Algebraic Functions":
        return "Equivalent Terminology"

    # Derivative applications may be described
    # with different but overlapping terminology.

    if concept == "Derivative Applications":
        return "Direct Curriculum Overlap"

    return "Related Curriculum Match"


##########################################
# ANALYZE CORE COMPETENCIES
##########################################

matched_core = []
unmatched_core = []

core_details = {}


for concept, search_terms in core_concepts.items():

    reference_terms = find_terms(
        search_terms,
        reference_text
    )

    comparison_terms = find_terms(
        search_terms,
        comparison_text
    )

    classification = classify_match(
        concept,
        reference_terms,
        comparison_terms
    )

    core_details[concept] = {
        "MAT 260": reference_terms,
        "Comparison Course": comparison_terms,
        "classification": classification
    }

    # A competency counts as matched when
    # evidence exists in BOTH syllabi.

    if reference_terms and comparison_terms:
        matched_core.append(concept)

    else:
        unmatched_core.append(concept)


##########################################
# CALCULATE CORE MATCH
##########################################

total_core = len(core_concepts)
matched_core_count = len(matched_core)

if total_core > 0:

    core_match_percentage = (
        matched_core_count / total_core
    ) * 100

else:

    core_match_percentage = 0.0


##########################################
# ANALYZE ADDITIONAL TOPICS
##########################################

additional_matches = []
additional_details = {}


for concept, search_terms in additional_concepts.items():

    comparison_terms = find_terms(
        search_terms,
        comparison_text
    )

    additional_details[concept] = comparison_terms

    if comparison_terms:
        additional_matches.append(concept)


##########################################
# PRINT HEADER
##########################################

print("=" * 70)
print("COURSE EQUIVALENCY COMPARISON")
print("=" * 70)

print(f"\nReference Course:")
print(f"  {reference_course}")

print(f"\nComparison Course:")
print(f"  {comparison_course}")


##########################################
# CORE SUMMARY
##########################################

print("\n" + "-" * 70)
print("CORE MAT 260 CURRICULUM MATCH")
print("-" * 70)

print(
    f"Core Curriculum Evidence Match: "
    f"{core_match_percentage:.2f}%"
)

print(
    f"Core Competencies Matched: "
    f"{matched_core_count} out of {total_core}"
)


##########################################
# MATCHED CORE COMPETENCIES
##########################################

print("\n\nMATCHED CORE COMPETENCIES")
print("=" * 70)

for concept in matched_core:

    details = core_details[concept]

    print(f"\n✓ {concept}")

    print(
        f"  Classification: "
        f"{details['classification']}"
    )

    print(
        f"  MAT 260 evidence: "
        f"{', '.join(details['MAT 260'])}"
    )

    print(
        f"  Comparison course evidence: "
        f"{', '.join(details['Comparison Course'])}"
    )


##########################################
# UNMATCHED CORE COMPETENCIES
##########################################

print("\n\nUNMATCHED CORE COMPETENCIES")
print("=" * 70)

for concept in unmatched_core:

    details = core_details[concept]

    print(f"\n✗ {concept}")

    print(
        f"  Classification: "
        f"{details['classification']}"
    )

    if details["MAT 260"]:

        print(
            f"  MAT 260 evidence: "
            f"{', '.join(details['MAT 260'])}"
        )

    else:

        print("  MAT 260 evidence: None")


    if details["Comparison Course"]:

        print(
            f"  Comparison course evidence: "
            f"{', '.join(details['Comparison Course'])}"
        )

    else:

        print(
            "  Comparison course evidence: None"
        )


##########################################
# ADDITIONAL COMPARISON COURSE COVERAGE
##########################################

print("\n\nADDITIONAL COMPARISON COURSE COVERAGE")
print("=" * 70)

print(
    "\nThese topics appear in the comparison "
    "course but are not included in the core "
    "MAT 260 rubric."
)

print("-" * 70)

for concept in additional_matches:

    print(f"\n+ {concept}")

    print(
        f"  Comparison course evidence: "
        f"{', '.join(additional_details[concept])}"
    )


##########################################
# FINAL SUMMARY
##########################################

print("\n\nCOURSE EQUIVALENCY SUMMARY")
print("=" * 70)

print(
    f"Reference Course: MAT 260"
)

print(
    f"Comparison Course: "
    f"{comparison_course}"
)

print(
    f"\nCore MAT 260 Evidence Match: "
    f"{matched_core_count}/{total_core} "
    f"({core_match_percentage:.2f}%)"
)

print(
    f"Additional Comparison Course Topics: "
    f"{len(additional_matches)}"
)

print(
    "\nCore competency interpretation:"
)

print(
    "The percentage represents the proportion "
    "of MAT 260 core competencies for which "
    "the comparison course syllabus contains "
    "supporting evidence."
)

print("=" * 70)
print("COMPARISON COMPLETE")
print("=" * 70)