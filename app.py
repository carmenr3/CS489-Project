
import os
import re
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from queries import (
    get_portland_two_night_stays,
    get_neighbourhoods_without_availability,
    get_december_reviews_by_city,
    get_repeat_reviewer_recommendations
)

# MongoDB connection
load_dotenv(
    Path(__file__).resolve().parent / ".env",
    override=True
)

password = os.getenv("MONGO_PASSWORD", "")

if not password or password == "REPLACE_WITH_YOUR_MONGODB_PASSWORD":
    raise RuntimeError("Set MONGO_PASSWORD in your .env file")

app = Flask(__name__)

client = MongoClient(
    host=os.getenv("MONGO_HOST", "127.0.0.1"),
    port=int(os.getenv("MONGO_PORT", "27017")),
    username=os.getenv("MONGO_USER", "admin"),
    password=password,
    authSource="admin",
    serverSelectionTimeoutMS=5000
)

db = client[os.getenv("MONGO_DB", "appdb")]


# Frontend
@app.get("/")
def home():
    return app.send_static_file("index.html")

# Query 1
@app.get("/api/available-listings")
def available_listings():

    raw_date = request.args.get("check_in", "")

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
        return jsonify({
            "error": "check_in must be YYYY-MM-DD"
        }), 400

    try:
        check_in = date.fromisoformat(raw_date)
        if check_in == date.max:
            raise ValueError("Invalid second night")
    except ValueError:
        return jsonify({"error": "Invalid check_in date"}), 400

    try:
        results = get_portland_two_night_stays(db, check_in)
        return jsonify(results)

    except PyMongoError:
        app.logger.exception("Query 1 failed")
        return jsonify({"error": "Database query failed"}), 503


# Query 2
@app.get("/api/empty-neighbourhoods")
def empty_neighbourhoods():

    try:
        year = int(request.args["year"])
        month = int(request.args["month"])

        if not (1 <= year <= 9998 and 1 <= month <= 12):
            raise ValueError("Invalid month or year")

    except (KeyError, ValueError):
        return jsonify({
            "error": "Provide a valid year and month"
        }), 400

    try:
        results = get_neighbourhoods_without_availability(
            db, year, month
        )
        return jsonify(results)

    except PyMongoError:
        app.logger.exception("Query 2 failed")
        return jsonify({"error": "Database query failed"}), 503


# Query 5
@app.get("/api/december-reviews")
def december_reviews():

    try:
        results = get_december_reviews_by_city(db)
        return jsonify(results)

    except PyMongoError:
        app.logger.exception("Query 5 failed")
        return jsonify({"error": "Database query failed"}), 503


# Query 6
@app.get("/api/rebook-recommendations")
def rebook_recommendations():

    try:
        results = get_repeat_reviewer_recommendations(db)
        return jsonify(results)

    except PyMongoError:
        app.logger.exception("Query 6 failed")
        return jsonify({"error": "Database query failed"}), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
