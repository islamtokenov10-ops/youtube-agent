#!/usr/bin/env python3
"""Basic YouTube title checks. Usage: python title_linter.py "Video title" """
import sys
def lint(title):
    notes = []
    n = len(title)
    if not title.strip(): notes.append("Title is empty.")
    if n > 70: notes.append(f"Long title ({n} characters); consider shortening.")
    if n < 20: notes.append(f"Very short title ({n} characters); ensure the promise is clear.")
    if title.count("!") > 1: notes.append("Multiple exclamation marks may look noisy.")
    if title.isupper() and any(c.isalpha() for c in title): notes.append("Avoid writing the whole title in uppercase.")
    if title.count("?") > 1: notes.append("Consider using at most one question mark.")
    if not notes: notes.append("No basic formatting issues detected; check accuracy and clarity manually.")
    return notes
if __name__ == "__main__":
    title = " ".join(sys.argv[1:]).strip()
    if not title:
        print('Usage: python title_linter.py "Video title"'); raise SystemExit(2)
    print("\\n".join("- " + x for x in lint(title)))
