"""Box through the Fly connector gateway. The gateway adds the key, so this file never sees one.

The gateway can read, download and upload. It cannot delete or share, which suits a tool that must never
touch an original.
"""
import hashlib
import json
import subprocess
import time

import httpx

INBOX = ("AsPrinted", "Inbox")
RESCUED = ("AsPrinted", "Rescued")
LIMIT = 50 * 1024 * 1024  # the gateway refuses larger requests


class BoxError(RuntimeError):
    pass


def find():
    return json.loads(subprocess.run(["sprite-env", "connectors", "find", "box"], capture_output=True,
                                     text=True, timeout=30).stdout or "{}")


def gateway():
    """The connection is looked up each time, so a reconnected Box account keeps working."""
    found = find()
    if found.get("match") != "connected":
        raise BoxError("Box is not connected to this Sprite. Connect it in the Fly dashboard, then try again.")
    return found["connector"]["gateway_base_url"]


def manage_url():
    """Where the owner reconnects Box when its sign-in runs out."""
    return (find().get("connector") or {}).get("manage_url")


class RetryReads(httpx.HTTPTransport):
    """Box's first answer after a quiet spell is sometimes a 500, and the next one works. Reads are asked again;
    uploads are not, so nothing is ever saved twice."""

    def handle_request(self, request):
        reply = super().handle_request(request)
        for wait in (2, 6):
            if request.method != "GET" or reply.status_code < 500:
                break
            reply.close()
            time.sleep(wait)
            reply = super().handle_request(request)
        return reply


def client():
    return httpx.Client(base_url=gateway(), timeout=httpx.Timeout(60, connect=10), transport=RetryReads())


def check(reply, what):
    if reply.status_code == 401 or "oauth" in reply.text[:300]:
        raise BoxError(f"Box would not let this Sprite {what}, because the Box sign-in has run out. "
                       "No file was read or changed. Reconnect Box in the Fly dashboard, then try again.")
    if reply.status_code >= 400:
        raise BoxError(f"Box refused to {what} (HTTP {reply.status_code}): {reply.text[:300]}")
    return reply


def items(box, folder_id):
    entries, offset = [], 0
    while True:
        page = check(box.get(f"/2.0/folders/{folder_id}/items",
                             params={"fields": "name,type,size,sha1,modified_at", "limit": 1000, "offset": offset}),
                     "list a folder").json()
        entries += page["entries"]
        offset += len(page["entries"])
        if not page["entries"] or offset >= page["total_count"]:
            return entries


def child(box, parent_id, name, kind="folder"):
    return next((e for e in items(box, parent_id) if e["type"] == kind and e["name"] == name), None)


def folder(box, path, make=True):
    """Find a folder by its path from the top of Box, making the missing parts if asked."""
    folder_id = "0"
    for name in path:
        found = child(box, folder_id, name)
        if found is None:
            if not make:
                return None
            found = check(box.post("/2.0/folders", json={"name": name, "parent": {"id": folder_id}}),
                          f"make the folder {name}").json()
        folder_id = found["id"]
    return folder_id


def info(box, file_id):
    return check(box.get(f"/2.0/files/{file_id}", params={"fields": "name,size,sha1,modified_at,file_version"}),
                 "read a file's details").json()


def download(box, file_id):
    data = check(box.get(f"/2.0/files/{file_id}/content", follow_redirects=True), "download a file").content
    return data, hashlib.sha1(data).hexdigest()


def upload(box, folder_id, name, data):
    """A new file only. Box answers 409 if the name is taken, and nothing is replaced."""
    if len(data) > LIMIT:
        raise BoxError(f"{name} is larger than the 50 MB the connector can send.")
    reply = box.post("/upload/files/content",
                     data={"attributes": json.dumps({"name": name, "parent": {"id": folder_id}})},
                     files={"file": (name, data)})
    entry = check(reply, f"save {name}").json()["entries"][0]
    if entry["sha1"] != hashlib.sha1(data).hexdigest():
        raise BoxError(f"Box saved {name}, but its fingerprint does not match what was sent.")
    return entry


def new_folder(box, parent_id, name):
    """A fresh folder for each rescue, so a second run never lands on top of the first."""
    taken = {e["name"] for e in items(box, parent_id) if e["type"] == "folder"}
    final = name if name not in taken else next(f"{name} ({n})" for n in range(2, 1000) if f"{name} ({n})" not in taken)
    return check(box.post("/2.0/folders", json={"name": final, "parent": {"id": parent_id}}),
                 f"make the folder {final}").json()
