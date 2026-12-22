import unittest
from unittest.mock import patch
import studio
from contacts import contacts


class ContactTests(unittest.TestCase):
    def test_local_modes(self):
        name = "sample.pdf"
        row = ("sample.pdf / page 1","Demo User | +91 00000 00000 | test@example.org",{})
        with patch.dict(studio.docs,{name:([row],[])},clear=True), patch("studio.ollama",side_effect=AssertionError):
            for query in ["phone no", "mobile number", "what's my phone no.?","contact number"]:
                data=dict(q=query,names=[name],mode="ask")
                self.assertEqual(studio.assistant(data,[],[],None)["answer"],"+91 00000 00000 [1]")
                self.assertEqual(studio.query(data)["hits"],[row[:2]])
                self.assertEqual(studio.query(dict(data,mode="search"))["hits"],[row[:2]])
            self.assertEqual(studio.query(dict(data,q="email id"))["answer"],"test@example.org [1]")

    def test_non_contacts(self):
        data=[([("report","Order ID: 1234567890 | name@example.org",{})],[])]
        self.assertFalse(contacts("phone",data)["hits"])
        self.assertIsNone(contacts("phone sales forecast",data))
        self.assertIsNone(contacts("phone no",[]))

    def test_multiple_numbers(self):
        data=[([("A","Phone: (212) 555-0100",{}),("B","Tel: 020 7946 0123",{})],[])]
        self.assertEqual(len(contacts("phone numbers",data)["hits"]),2)
