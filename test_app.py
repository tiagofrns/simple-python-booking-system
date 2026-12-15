import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import create_app


class BookingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "agenda.sqlite"
        self.app = create_app(self.db)
        self.app.testing = True
        self.client = self.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.data = dict(token=session["token"], satellite="ISS", antenna="ANT-01",
                             day="2030-01-01", start="09:00", minutes="15")

    def book(self, **changes):
        return self.client.post("/reservas", data=self.data | changes, follow_redirects=True).text

    def test_persistence(self):
        self.assertIn("Reserva criada.", self.book())
        reopened = create_app(self.db).test_client()
        self.assertIn("<strong>ISS</strong>", reopened.get("/?day=2030-01-01").text)

    def test_cancel(self):
        self.book()
        page = self.client.post("/reservas/1/cancelar", data=self.data, follow_redirects=True)
        self.assertIn("Não há reservas", page.text)
        self.assertIn("Reserva criada.", self.book())

    def test_conflict(self):
        self.book()
        for start in ("08:56", "09:00", "09:12"):
            self.assertIn("já tem uma reserva", self.book(start=start))

    def test_touching(self):
        self.book()
        self.assertIn("Reserva criada.", self.book(start="09:15"))
        self.assertIn("Reserva criada.", self.book(start="08:45"))

    def test_parallel_antennas(self):
        self.book()
        self.assertIn("Reserva criada.", self.book(antenna="ANT-02"))

    def test_overnight(self):
        self.book(start="23:55")
        self.assertIn("<strong>ISS</strong>", self.client.get("/?day=2030-01-02").text)
        self.assertIn("já tem uma reserva", self.book(day="2030-01-02", start="00:09"))
        self.assertIn("Reserva criada.", self.book(day="2030-01-02", start="00:10"))

    def test_invalid_fields(self):
        for changes in (dict(minutes=0), dict(minutes=1441), dict(satellite="  "),
                        dict(antenna="ANT-04"), dict(start="25:10")):
            self.assertIn("Verifica a antena", self.book(**changes))
        self.assertEqual(self.client.get("/?day=2030-02-30").status_code, 400)

    def test_filter_by_satellite(self):
        self.book()
        self.book(antenna="ANT-02", satellite="Sentinel-2")
        page = self.client.get("/?day=2030-01-01&q=Sentinel").text
        self.assertIn("<strong>Sentinel-2</strong>", page)
        self.assertNotIn("<strong>ISS</strong>", page)
        self.assertIn("A filtrar por satélite", page)

    def test_export_csv(self):
        self.book()
        export = self.client.get("/exportar?day=2030-01-01", follow_redirects=True).text
        self.assertIn("antenna,satellite,start,end", export)
        self.assertIn("ANT-01,ISS,2030-01-01T09:00:00,2030-01-01T09:15:00", export)
        again = self.client.get("/exportacoes?f=reservas-2030-01-01.csv")
        self.assertIn("ANT-01,ISS,2030-01-01T09:00:00,2030-01-01T09:15:00", again.text)

    def test_concurrent_bookings(self):
        def request_booking(satellite):
            client = self.app.test_client()
            client.get("/")
            with client.session_transaction() as session:
                data = self.data | dict(satellite=satellite, token=session["token"])
            return client.post("/reservas", data=data, follow_redirects=True).text

        with ThreadPoolExecutor(max_workers=2) as pool:
            pages = list(pool.map(request_booking, ["ISS", "Sentinel"]))
        self.assertEqual(sum("Reserva criada." in page for page in pages), 1)
        self.assertEqual(sum("já tem uma reserva" in page for page in pages), 1)


if __name__ == "__main__":
    unittest.main()
