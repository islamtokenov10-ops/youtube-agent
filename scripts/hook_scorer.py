#!/usr/bin/env python3
"""Heuristic hook scorer. Usage: python hook_scorer.py "Your opening line" """
import sys, re
def score(text):
    words = re.findall(r"\b[\w'-]+\b", text)
    s = 0
    if 6 <= len(words) <= 22: s += 2
    if re.search(r"\d", text): s += 1
    if re.search(r"\b(why|how|what|secret|mistake|until|never|imagine)\b", text, re.I): s += 2
    if re.search(r"\b(you|your)\b", text, re.I): s += 1
    if len(text) > 180: s -= 2
    if text.strip().endswith("?"): s += 1
    return max(0, min(10, s))
if __name__ == "__main__":
    line = " ".join(sys.argv[1:]).strip()
    if not line:
        print('Usage: python hook_scorer.py "Your opening line"'); raise SystemExit(2)
    print(f"Heuristic hook score: {score(line)}/10")
    print("Use this as a writing aid, not a prediction of audience retention.")
