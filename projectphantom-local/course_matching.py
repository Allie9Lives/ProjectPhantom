##########################################
# Course Transfer Equivalency Matcher
#
# PURPOSE:
# Backend logic for UI integration. 
# Compares an uploaded syllabus text against 
# one of 7 UTAMPA math courses.
##########################################

# 1. THE MASTER COURSE DICTIONARY
# This stores the learning outcomes and search keywords for all 7 UTAMPA courses.
# Having this in-memory is highly efficient as it eliminates file I/O for the reference courses.

utampa_course_catalog = {
    "MAT 155": {
        "Social Choice": ["voting", "fair division", "apportionment"],
        "Graph Theory": ["graph theory"],
        "Financial Mathematics": ["investments", "purchases", "loans"],
        "Probability": ["probability", "odds"],
        "Statistics Basics": ["five number summaries", "standard deviation", "normal distributions"],
        "Regression": ["linear regression"]
    },
    "MAT 160": {
        "Function Analysis": ["linear", "quadratic", "polynomial", "rational", "exponential", "logarithmic"],
        "Systems": ["systems of equations", "inequalities"],
        "Graphing Technology": ["graph functions", "graphical methods"]
    },
    "MAT 170": {
        "Function Operations": ["composition", "inverses", "one-to-one"],
        "Transcendental Functions": ["exponential", "logarithmic", "trigonometric", "asymptotic behavior"],
        "Trigonometric Fundamentals": ["degree and radian", "right-triangle", "unit-circle"],
        "Trigonometric Identities": ["trigonometric identities"],
        "Coordinate Systems": ["rectangular", "polar coordinates", "polar equations"]
    },
    "MAT 201": {
        "Data Visualization": ["histograms", "bar plots", "pie charts", "dot plots", "scatter plots"],
        "Descriptive Statistics": ["central tendency", "variation", "quantiles"],
        "Probability Basics": ["probabilities", "expected values"],
        "Inferential Statistics": ["confidence intervals", "hypothesis tests", "population parameter"],
        "Regression Analysis": ["regression", "correlation"]
    },
    "MAT 225": {
        "Limits & Continuity": ["limits", "continuity"],
        "Differentiation Fundamentals": ["derivatives", "rates of change", "differentiation rules"],
        "Business Applications of Derivatives": ["marginal cost", "marginal revenue", "marginal profit", "optimization", "elasticity of demand"],
        "Integration Fundamentals": ["antiderivatives", "definite integrals", "substitution"],
        "Business Applications of Integrals": ["consumer surplus", "producer surplus", "accumulation"],
        "Multivariable Calculus": ["functions of several variables", "partial derivatives", "constrained optimization"]
    },
    "MAT 260": {
        "Limits": ["limit", "limits", "one-sided limits", "limits at infinity", "infinite limits"],
        "Continuity": ["continuity", "continuous", "discontinuities"],
        "Differentiation Rules": ["derivative", "product rule", "quotient rule", "chain rule", "implicit differentiation"],
        "Derivative Applications": ["tangent line", "rate of change", "extrema", "concavity", "points of inflection", "related rates", "optimization"],
        "L'Hôpital's Rule": ["l’hôpital", "l'hopital", "indeterminate forms"],
        "Integration": ["integral", "integrals", "definite", "indefinite", "substitution", "area", "initial conditions"],
        "Fundamental Theorem": ["fundamental theorem of calculus"]
    },
    "MAT 261": {
        "Advanced Integration Techniques": ["integration by parts", "trigonometric integration", "trigonometric substitution", "partial fractions", "improper integrals"],
        "Applications of Integrals": ["areas between curves", "volumes by slicing", "volumes by cylindrical shells", "arc length"],
        "Sequences & Series": ["sequences", "infinite series", "convergence", "power series", "taylor", "maclaurin"],
        "Parametric & Polar": ["parametric equations", "polar coordinates"]
    }
}

# 2. THE MATCHING LOGIC

def evaluate_transfer_credit(selected_utampa_course, uploaded_syllabus_text):
    """
    Compares uploaded syllabus text against the requested UTAMPA course rubric.
    Returns a dictionary of the results for the UI to display.
    """
    
    # Validate the selected course exists in the catalog
    if selected_utampa_course not in utampa_course_catalog:
        return {"error": f"Course '{selected_utampa_course}' not found in UTAMPA catalog."}
        
    course_rubric = utampa_course_catalog[selected_utampa_course]
    
    matched_competencies = []
    unmatched_competencies = []
    
    total_competencies = len(course_rubric)
    syllabus_text_lower = uploaded_syllabus_text.lower()
    
    # Evaluate the uploaded text against the core competencies
    for concept, search_terms in course_rubric.items():
        
        found_terms = [term for term in search_terms if term.lower() in syllabus_text_lower]
        
        if found_terms:
            matched_competencies.append({
                "concept": concept,
                "evidence_found": found_terms
            })
        else:
            unmatched_competencies.append(concept)
            
    # Calculate match percentage
    match_percentage = (len(matched_competencies) / total_competencies) * 100 if total_competencies > 0 else 0
    
    # Return structured data for the UI
    return {
        "utampa_course": selected_utampa_course,
        "match_score": round(match_percentage, 2),
        "competencies_met": len(matched_competencies),
        "total_competencies": total_competencies,
        "matched_details": matched_competencies,
        "missing_competencies": unmatched_competencies
    }

# 3. EXAMPLE USAGE FOR YOUR UI PARTNER
# This block shows the UI student how they can call your function.
if __name__ == "__main__":
    
    # Example scenario: User selected MAT 260 in the UI and uploaded a text file
    ui_dropdown_selection = "MAT 260"
    
    # In reality, the UI will read the uploaded file and pass the string to your function.
    # We will simulate a fake uploaded syllabus text here:
    simulated_uploaded_text = """
    This course covers limits, continuity, and the derivative.
    Students will learn the product rule, quotient rule, and chain rule.
    Applications include related rates and optimization. We will also cover
    integrals, substitution, and the fundamental theorem of calculus.
    """
    
    # Call the backbone function
    result = evaluate_transfer_credit(ui_dropdown_selection, simulated_uploaded_text)
    
    # Print results (The UI framework will render this dictionary into HTML/React)
    import json
    print(json.dumps(result, indent=2))
