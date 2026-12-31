"""Run with: python -m unittest discover tests   (no database needed)"""
import datetime, os, pathlib, sys, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ.update(APP_PASSWORD="test-only", APP_SECRET="test-only-secret")
import app, leads

DAY = datetime.date(2026, 12, 31)


class Leads(unittest.TestCase):
    def test_contact_becomes_a_lead(self):
        r = leads.lead_rows([{"email": "a@b.example", "first_name": "A", "company": "B", "stage": "Meeting", "added": "2026-12-29"}], DAY)[0]
        self.assertEqual((r[0], r[1], r[4], r[9], r[12]), ("c:a@b.example", "A", "B", "Meeting booked", 2))

    def test_saved_edits_win_and_removed_leads_go(self):
        rows = leads.lead_rows([{"email": "a@b.example"}, {"email": "c@d.example"}], DAY)
        out = leads.merge(rows, {"c:a@b.example": {"name": "New"}, "c:c@d.example": {"deleted": True}}, DAY)
        self.assertEqual([(r[0], r[1]) for r in out], [("c:a@b.example", "New")])

    def test_page_text_cannot_close_the_script(self):
        body = leads.render([["c:x", "</script><b>", *[""] * 12]]).body.decode()
        self.assertNotIn("</script><b>", body)

    def test_do_not_contact_unsubscribes_by_email_and_domain(self):
        people = [{"email": "a@b.example"}, {"email": "c@d.example"}]
        with mock.patch.object(leads.contacts_db, "listing", return_value=people), mock.patch.object(leads, "_put"), \
             mock.patch.object(leads, "unsubscribe") as un:
            leads.block([{"v": "b.example"}, {"v": "z@z.example"}])
        self.assertEqual({c.args[0] for c in un.call_args_list}, {"a@b.example", "z@z.example"})


class SignIn(unittest.TestCase):
    def ok(self, token): return app.signed_in(mock.Mock(cookies={app.COOKIE: token}))

    def test_cookie(self):
        now = int(datetime.datetime.now().timestamp())
        good = app._sign(now + 60)
        self.assertTrue(self.ok(good))
        for bad in ("", "x", good + "0", app._sign(now - 60), f"{now + 999}.{good.split('.')[1]}"): self.assertFalse(self.ok(bad), bad)


if __name__ == "__main__": unittest.main()
