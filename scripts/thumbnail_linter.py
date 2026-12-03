#!/usr/bin/env python3
"""Checklist-style thumbnail concept linter. Pass a concept description as arguments."""
import sys, re
def check(text):
    flags = []
    if len(text.split()) < 8: flags.append("Description may be too vague; specify subject, action, and composition.")
    if not re.search(r"\b(left|right|center|foreground|background|close-up|closeup)\b", text, re.I):
        flags.append("Add a clear composition or subject placement.")
    if not re.search(r"\b(text|words|no text|without text|caption)\b", text, re.I):
        flags.append("State whether the thumbnail contains text.")
    if not re.search(r"\b(contrast|bright|dark|color|colour|lighting)\b", text, re.I):
        flags.append("Specify contrast, color, or lighting.")
    if not flags: flags.append("Basic concept details are present; verify mobile-size readability.")
    return flags
if __name__ == "__main__":
    concept = " ".join(sys.argv[1:]).strip()
    if not concept:
        print('Usage: python thumbnail_linter.py "Describe your thumbnail concept"'); raise SystemExit(2)
    print("\\n".join("- " + x for x in check(concept)))
