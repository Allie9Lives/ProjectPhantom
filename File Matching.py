##########################################
# File Comparison Tool - Starter Code
# This program reads two source texts, 
# compares them word-for-word, calculates 
# the match percentage, and prints matches.
##########################################

# We should figure out if there is a way to make the program know which .txt files to pull to compare School 1 syllabus to UT syllabus.
# Or if there is a way to get it tp pull it from the web in some other format. For now, we have .txt
# Set the filenames you want to compare.

# Make sure this program is saved in the same file that the two .txt files being compared are saved. 
filename1 = "pickanysyllabus.txt"
filename2 = "UTsyllabus.txt"

stop_words = {"the", "and", "in", "is", "or", "to", "of", "it", "a", "it's", "but", "was", "when", "which", "on", "be", "will", "been",
              "that", "as", "had", "not", "from", "this", "so", "were", "could", "have", "more", "would", "some", "now", "with",
              "without", "for", "these"}

def get_words_from_file(filename):
    """Reads a file, converts to lowercase, and splits into a list of words."""
    with open(filename, "r") as f:
        text = f.read()
        text = text.lower()
        
        # Split into all words
        all_words = text.split()
        
        # List comprehension to keep only the words not in our stop_words set
        filtered_words = [word for word in all_words if word not in stop_words]
        
        return filtered_words

########
# MAIN #
########

# 1. Get the word lists from both files
words1 = get_words_from_file(filename1)
words2 = get_words_from_file(filename2)

# 2. Track the matching words
matched_words = []

# 3. Compare word-for-word (positionally)
# zip() pairs up the elements: (words1[0], words2[0]), (words1[1], words2[1])...
# It automatically stops at the end of the shorter list.
for w1, w2 in zip(words1, words2):
    if w1 == w2:
        matched_words.append(w1)

# 4. Calculate the match percentage
# Use the length of the longer file as the denominator to ensure an accurate 
# percentage if the files are different lengths.
max_length = max(len(words1), len(words2))

if max_length > 0:
    match_percentage = (len(matched_words) / max_length) * 100
else:
    match_percentage = 0.0

# 5. Print the results
print(f"Match Percentage: {match_percentage:.2f}%")
print(f"Total Matches: {len(matched_words)}")
print("\nMatched Words:")
print(matched_words)