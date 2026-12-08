import os
import socket

import redis
from flask import Flask

app = Flask(__name__)

VERSION = os.getenv("APP_VERSION", "dev")
HOSTNAME = socket.gethostname()  # dans Kubernetes : le nom du Pod
state = {"healthy": True}

cache = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    socket_connect_timeout=1,
    socket_timeout=1,
)


@app.get("/")
def index():
    try:
        visites = str(cache.incr("visites"))
    except redis.RedisError:
        visites = "indisponible"
    return f"Bonjour ! version={VERSION} pod={HOSTNAME} visites={visites}\n"


@app.get("/health")
def health():
    if state["healthy"]:
        return "ok\n"
    return "malade\n", 500


@app.get("/sick")
def sick():
    """Simule une panne applicative : /health répond désormais 500."""
    state["healthy"] = False
    return "Ce pod est maintenant malade (/health renvoie 500).\n"


@app.get("/crash")
def crash():
    """Simule un plantage brutal du processus."""
    os._exit(1)
