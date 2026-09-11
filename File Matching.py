##########################################
# Course Competency Matcher
# Scans entire files for a specific list
# of required math concepts to determine 
# course equivalency.
##########################################

# This is where we upload the two syllibi that are being compared.

filename1 = "MAT 260 CALCULUS I UTAMPA.txt"
filename2 = "Florida Southwestern State College MAC 2311.txt"

# We should probably work on this part more. 
# Keep these lowercase when inputting. 
required_concepts = [
    "limits",
    "analytical strategies",
    "continuity",
    "continuous",
    "derivatives of functions"
    "discontinuity",
    "discontinuous", 
    "differentiation", 
    "basic integration", 
    "polynomials", 
    "trigonometric functions", 
    "exponential functions", 
    "logarithmic functions", 
    "related rates", 
    "optimization", 
    "fundamental theorem of calculus"
]

def get_file_text(filename):
    """Reads the entire file and converts it to lowercase."""
    with open(filename, "r", encoding="utf-8") as f:
        return f.read().lower()

########
# MAIN #
########

# 1. Grab the full, raw, lowercased text of both files
text1 = get_file_text(filename1)
text2 = get_file_text(filename2)

# 2. Track which concepts appear in BOTH files
shared_concepts = []

# 3. Check each concept in our rubric
for concept in required_concepts:
    if concept in text1 and concept in text2:
        shared_concepts.append(concept)

# 4. Calculate the percentage based on the preset list
if len(required_concepts) > 0:
    match_percentage = (len(shared_concepts) / len(required_concepts)) * 100
else:
    match_percentage = 0.0

# 5. Print the results
print(f"Competency Match: {match_percentage:.2f}%")
print(f"Concepts Found in Both Syllabi: {len(shared_concepts)} out of {len(required_concepts)}")
print("\nShared Concepts:")
for concept in shared_concepts:
    print(f"- {concept.title()}")