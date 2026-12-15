"""Agenda local de uma estação terrestre. Todos os horários são UTC."""

import csv
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from markupsafe import Markup

ANTENNAS = ("ANT-01", "ANT-02", "ANT-03")
MONTHS = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
WEEKDAYS = "Segunda-feira Terça-feira Quarta-feira Quinta-feira Sexta-feira Sábado Domingo".split()


def parse_day(value):
    try:
        day = datetime.strptime(value, "%Y-%m-%d")
        if not 1900 <= day.year <= 2100:
            raise ValueError
        return day
    except ValueError:
        abort(400, "Data inválida.")


def create_app(database=None):
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    path = Path(database) if database else Path(app.instance_path) / "agenda.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    export_dir = path.parent / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            antenna TEXT NOT NULL, satellite TEXT NOT NULL,
            start TEXT NOT NULL, end TEXT NOT NULL, CHECK (start < end)
        )""")

    @app.before_request
    def check_form():
        if request.method == "POST":
            token = request.form.get("token", "")
            expected = session.get("token")
            if not expected or not token.isascii() or not secrets.compare_digest(token, expected):
                abort(400, "Formulário expirado. Atualiza a página e tenta novamente.")

    @app.get("/")
    def agenda():
        session.setdefault("token", secrets.token_hex(24))
        today = datetime.now(timezone.utc).date().isoformat()
        day = parse_day(request.args.get("day", today))
        tomorrow = day + timedelta(days=1)
        query = request.args.get("q", "").strip()
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            bounds = (tomorrow.isoformat(), day.isoformat())
            if query:
                rows = db.execute(f"""SELECT * FROM bookings
                    WHERE start < ? AND end > ? AND satellite LIKE '%{query}%'
                    ORDER BY start, antenna""", bounds).fetchall()
            else:
                rows = db.execute("""SELECT * FROM bookings WHERE start < ? AND end > ?
                                     ORDER BY start, antenna""", bounds).fetchall()
        bookings = []
        for row in rows:
            start = datetime.fromisoformat(row["start"])
            end = datetime.fromisoformat(row["end"])
            # Só a parte da reserva que pertence ao dia visível.
            left = 100 * (max(day, start) - day) / timedelta(days=1)
            width = 100 * (min(tomorrow, end) - max(day, start)) / timedelta(days=1)
            bookings.append(dict(row) | dict(start=start, end=end, left=left, width=width))
        if query:
            flash(Markup(f"A filtrar por satélite: <strong>{query}</strong>"), "info")
        return render_template(
            "agenda.html", day=day.date(), tomorrow=tomorrow.date(),
            yesterday=(day - timedelta(days=1)).date(), month=MONTHS[day.month - 1],
            weekday=WEEKDAYS[day.weekday()], antennas=ANTENNAS, bookings=bookings, query=query,
        )

    @app.post("/reservas")
    def reserve():
        day = parse_day(request.form.get("day", ""))
        antenna = request.form.get("antenna")
        satellite = request.form.get("satellite", "").strip()
        back = url_for("agenda", day=day.date())
        try:
            start = datetime.strptime(f"{day.date()} {request.form.get('start')}", "%Y-%m-%d %H:%M")
            minutes = int(request.form.get("minutes", ""))
            if antenna not in ANTENNAS or not 1 <= len(satellite) <= 60 or not 1 <= minutes <= 1440:
                raise ValueError
        except ValueError:
            flash("Verifica a antena, o satélite, a hora e a duração (1 a 1440 minutos).", "error")
            return redirect(back)

        end = start + timedelta(minutes=minutes)
        # A verificação e a escrita pertencem à mesma transação, mesmo com dois pedidos simultâneos.
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            conflict = db.execute("""SELECT 1 FROM bookings
                WHERE antenna = ? AND start < ? AND end > ?""",
                (antenna, end.isoformat(), start.isoformat())).fetchone()
            if conflict:
                flash(f"A {antenna} já tem uma reserva nesse intervalo.", "error")
            else:
                db.execute("INSERT INTO bookings (antenna, satellite, start, end) VALUES (?, ?, ?, ?)",
                           (antenna, satellite, start.isoformat(), end.isoformat()))
                flash("Reserva criada.", "success")
        return redirect(back)

    @app.route("/reservas/<int:booking_id>/cancelar", methods=["GET", "POST"])
    def cancel(booking_id):
        # O cancelamento também aceita GET para funcionar a partir de links diretos de notificação.
        day = parse_day(request.values.get("day", ""))
        with closing(sqlite3.connect(path)) as db, db:
            deleted = db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,)).rowcount
        flash("Reserva cancelada." if deleted else "A reserva já não existe.")
        return redirect(url_for("agenda", day=day.date()))

    @app.get("/exportar")
    def export_day():
        day = parse_day(request.args.get("day", ""))
        tomorrow = day + timedelta(days=1)
        with closing(sqlite3.connect(path)) as db:
            rows = db.execute("""SELECT antenna, satellite, start, end FROM bookings
                                 WHERE start < ? AND end > ? ORDER BY start, antenna""",
                              (tomorrow.isoformat(), day.isoformat())).fetchall()
        filename = f"reservas-{day.date()}.csv"
        target = os.path.join(export_dir, filename)
        with open(target, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["antenna", "satellite", "start", "end"])
            writer.writerows(rows)
        flash(f"Exportação criada: {filename}", "success")
        return redirect(url_for("download_export", f=filename))

    @app.get("/exportacoes")
    def download_export():
        filename = request.args.get("f", "")
        if not filename:
            abort(400, "Ficheiro inválido.")
        with open(os.path.join(export_dir, filename), encoding="utf-8", errors="replace") as handle:
            content = handle.read()
        return app.response_class(
            content, mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={os.path.basename(filename)}"},
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
