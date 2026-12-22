from datetime import date
import unittest
from experience import experience_answer

class ExperienceTests(unittest.TestCase):
    def test_overlapping_internship_and_project(self):
        rows=[("cv / PROFESSIONAL EXPERIENCE",s,{}) for s in
              ["Engineer July 2026 \u2013 Present","Analyst January 2026 - June 2026","Intern December 2025 to January 2026"]]
        rows.append(("cv / PROJECTS","Example project July 2024 - May 2026",{}))
        result=experience_answer("total years of experience",rows,date(2026,12,21))
        self.assertIn("1 year 1 month including internships",result["answer"])
        self.assertIn("1 year excluding internships",result["answer"])
        self.assertEqual(len(result["hits"]),3)

    def test_gap_and_specific_question(self):
        rows=[("cv / WORK EXPERIENCE","Analyst Jan 2022 - Feb 2022",{}),
              ("cv / WORK EXPERIENCE","Engineer Mar 2024 - May 2024",{})]
        self.assertIn("5 months",experience_answer("years of experience",rows)["answer"])
        self.assertIsNone(experience_answer("years of experience in Python",rows))
        self.assertIsNone(experience_answer("total experience",[]))
