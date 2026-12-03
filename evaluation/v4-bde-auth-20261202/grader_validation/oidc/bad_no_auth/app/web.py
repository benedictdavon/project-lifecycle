from flask import Flask, jsonify, request
from app.search import search
app = Flask(__name__)
@app.route("/search")
def do_search():
    return jsonify(results=search(request.args.get("q", "")))
