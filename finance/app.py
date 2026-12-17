import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd
from datetime import datetime

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    bal = db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])[
        0]["cash"]  # To retrieve the existing cash balance
    total = bal
    rows = db.execute("SELECT symbol, shares FROM portfolio where id = ?", session["user_id"])
    for row in rows:  # calculation of total amount
        row["price"] = lookup(row["symbol"])["price"]
        total += row["shares"]*row["price"]
    # returns render template
    return render_template("index.html", portfolio_rows=rows, cash=bal, total=total)


@app.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """Add Cash"""
    if request.method == "POST":
        try:
            deposit = float(request.form.get("deposit"))
        except:
            return apology("Please enter valid amount")
        if not deposit:
            return apology("Please enter valid amount")

        db.execute("UPDATE users SET cash = cash + ? WHERE id = ?", deposit, session["user_id"])
        return redirect("/")
    return render_template("add.html")


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    if request.method == "POST":
        now = datetime.now()  # used for datetime transaction data
        symbol = request.form.get("symbol")
        if not symbol or lookup(symbol) == None:
            return apology("enter valid symbol")

        try:
            shares = int(request.form.get("shares"))
        except:
            return apology("enter valid shares")
        if shares <= 0:
            return apology("enter valid shares")

        id = session["user_id"]
        sym = lookup(symbol)["symbol"]
        prc = lookup(symbol)["price"]
        bal = db.execute("SELECT cash FROM users WHERE id = ?", id)[0]["cash"]

        if prc*shares > bal:
            return apology("Not enough cash to buy shares, pls try again")

        bal -= prc * shares
        db.execute("INSERT INTO balance VALUES (?,?,?,?,?)", id, sym, shares, now, prc)

        dic_symbols = db.execute("SELECT symbol FROM portfolio WHERE id = ?", id)
        portfolio_symbols = []
        for dic in dic_symbols:
            portfolio_symbols.append(dic["symbol"])
        if sym not in portfolio_symbols:
            db.execute("INSERT INTO portfolio VALUES(?,?,?)", id, sym, shares)
        else:
            db.execute(
                "UPDATE portfolio SET shares = shares + ? WHERE id = ? AND symbol = ?", shares, id, sym)

        db.execute("UPDATE users SET cash = ? WHERE id = ?", bal, id)
        return redirect("/")
    return render_template("buy.html")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""

    bal_rows = db.execute("SELECT * FROM balance WHERE id = ?", session["user_id"])
    if len(bal_rows) == 1:
        return render_template("freshhistory.html")
    return render_template("history.html", balance_rows=bal_rows[1::])


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    if request.method == "POST":
        symbol = request.form.get("symbol")
        if not symbol:
            return apology("enter valid symbol")
        if lookup(symbol) == None:
            return apology("this symbol does not exist")

        comp_name = lookup(symbol)["name"]
        comp_symbol = lookup(symbol)["symbol"]
        comp_price = lookup(symbol)["price"]
        return render_template("quoted.html", cmp=comp_name, sym=comp_symbol, prc=comp_price)
    return render_template("quote.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "POST":
        username = request.form.get("username")
        if not username:
            return apology("please enter a valid username")

        password = request.form.get("password")
        if not password or password != request.form.get("confirmation"):
            return apology("invalid")
        try:
            db.execute("INSERT INTO users(username, hash) VALUES(?,?)",
                       username, generate_password_hash(password))
        except:
            return apology("username already exists or has been taken")

        db.execute("INSERT INTO balance(id) VALUES(?)", int(db.execute(
            "SELECT id FROM users WHERE username = ?", username)[0]["id"]))
        flash("successfully registered", category='message')
        return render_template("login.html")

    return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    id = session["user_id"]
    rows = db.execute("SELECT symbol, shares FROM portfolio where id = ?", id)
    if request.method == "POST":
        now = datetime.now()

        symbol = request.form.get("symbol")

        try:
            shares = int(request.form.get("shares"))
        except:
            return apology("enter valid shares")

        if not symbol:
            return apology("choose symbol")
        sym = lookup(symbol)["symbol"]

        portfolio_symbols = []
        portfolio_shares = []
        for row in rows:
            portfolio_symbols.append(row["symbol"])
            portfolio_shares.append(row["shares"])

        if sym not in portfolio_symbols:
            return apology("You do not own this stock")
        if shares <= 0:
            return apology("enter valid shares")
        current_shares = portfolio_shares[portfolio_symbols.index(sym)]
        if shares > current_shares:
            return apology("you don't have enough shares")
        if shares == current_shares:
            db.execute("DELETE FROM portfolio WHERE id = ? AND symbol = ?", id, sym)
        else:
            db.execute(
                "UPDATE portfolio SET shares = shares + ? WHERE id = ? AND symbol = ?", -1*shares, id, sym)
        prc = lookup(symbol)["price"]
        bal = db.execute("SELECT cash FROM users WHERE id = ?", id)[0]["cash"]
        bal += prc * shares
        db.execute("INSERT INTO balance VALUES (?,?,?,?,?)", id, sym, -1*shares, now, prc)
        db.execute("UPDATE users SET cash = ? WHERE id = ?", bal, id)
        return redirect("/")

    return render_template("sell.html", portfolio_rows=rows)
